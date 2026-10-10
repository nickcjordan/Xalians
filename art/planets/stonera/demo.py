"""The review page for Stonera: the planet large with layer toggles, at the map's sizes beside today's dot,
and what is in it. Run from the repo root after textures.py: python art/planets/stonera/demo.py  (writes demo.html)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
from build import HERE, svg  # noqa: E402

PAGE = '''<title>Stonera, Living</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&family=Martian+Mono:wght@400;600&family=Saira:wght@500;700&display=swap" rel="stylesheet">
<style>
/* One dark look, the site's own: a room of warm near-black, ink for text, the metal's cool grey as the only accent. Layout: the planet
   first and large, the controls under it, then the planet at map sizes beside today's dot, then what is in it. */
:root {
  --room: #121014; --s1: #1b181d; --edge: #2e2a31; --ink: #e9e3d6; --ink2: #b4ad9f; --ink3: #8a8478; --storm: #b8c4d2;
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
.dot { width: 22px; height: 22px; border-radius: 50%%; background: #8a8278; box-shadow: 0 0 0 1px #3a3640; }
.list { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 18px 28px; }
.list div { border-top: 1px solid var(--edge); padding-top: 12px; min-width: 0; }
.list b { font: 700 15px/1.3 var(--display); letter-spacing: .05em; text-transform: uppercase; display: block; margin-bottom: 6px; }
.list p { color: var(--ink2); font-size: 15px; }
.list q { color: var(--ink); font-style: italic; quotes: none; }
.notes p + p { margin-top: 10px; }
.notes p { color: var(--ink2); }
.hide-dust .lyr-dust, .hide-debris .lyr-debris, .hide-impact .lyr-impact, .hide-glint .lyr-glint, .hide-sun .lyr-sun, .hide-air .lyr-air, .hide-air .lyr-haze { display: none; }
.motion-note { display: none; color: var(--ink3); font-size: 14px; margin-top: 8px; text-align: center; }
@media (prefers-reduced-motion: reduce) { .motion-note { display: block; } }
</style>
<div class="wrap">
  <p class="kicker">Living planet &middot; the Rock world</p>
  <h1>Stonera</h1>
  <p class="lede">The stone giant, drawn as an animated SVG from its history: a dark rocky world cratered and cut by canyons under a thin grey air, the Chasm blasted into it with a strip-mine spiraling down to an ocean of liquid metal, rubble hanging over it, grey skies and dust, and now and then a meteor strike from the Jorian Belt.</p>
  <div class="stage">
    %(BIG)s
    <p class="motion-note">Your system asks for reduced motion, so it starts paused. Press Play to watch it turn.</p>
    <div class="controls" role="group" aria-label="Layers and playback">
      <label><input type="checkbox" id="l-dust" data-l="dust" checked>Dust</label>
      <label><input type="checkbox" id="l-debris" data-l="debris" checked>Rubble over the Chasm</label>
      <label><input type="checkbox" id="l-glint" data-l="glint" checked>Metal glint</label>
      <label><input type="checkbox" id="l-impact" data-l="impact" checked>Meteor strikes</label>
      <label><input type="checkbox" id="l-sun" data-l="sun" checked>Night side</label>
      <label><input type="checkbox" id="l-air" data-l="air" checked>Atmosphere</label>
      <button type="button" id="pause" aria-pressed="false">Pause</button>
      <button type="button" id="fast" aria-pressed="false">Spin 8&times;</button>
    </div>
  </div>

  <section>
    <h2>At the map's size</h2>
    <p class="lede" style="margin:0 0 16px">The home page map shows fourteen worlds at once, so each planet is small there. Here is the same planet at the sizes it would be drawn, beside the dot it would replace.</p>
    <div class="sizes">
      <div class="cell"><span class="dot" aria-hidden="true"></span><span class="cap">Today: Stonera on the map</span></div>
      <div class="cell">%(MID)s<span class="cap">Map on a wide screen, 150 px</span></div>
      <div class="cell">%(SMALL)s<span class="cap">Map on a phone, 76 px</span></div>
    </div>
  </section>

  <section>
    <h2>What is in it</h2>
    <div class="list">
      <div><b>A dark stone world</b><p><q>A dark, desolate and rocky planet with an incredibly thin atmosphere.</q> Warm grey-brown rock drawn as one lit height field, dark low plains and paler highlands, faint rust and ochre where it is <q>carpeted in valuable minerals and rare earth metals</q>.</p></div>
      <div><b>Craters and canyons</b><p><q>Deep fissures, rocky craters, and rugged, inhospitable mountains that have been cleaved into various spires and canyons.</q> Craters at every scale with rims, bowls, ejecta and shadows, a few great gorges with side canyons, ridged mountains split into spires; the youngest craters keep pale rays.</p></div>
      <div><b>Murky lakes</b><p><q>Toxic, murky lakes dyed brown or grey by heavy mineral sediment</q>, about one percent of the surface: level water in the floors of a few craters.</p></div>
      <div><b>The Chasm</b><p><q>Where the earth was ripped away, a gaping hole now descends into a deep ocean of liquified metal.</q> A torn wound in the crust: broken, slumped terraces and rubble fans down to a near-black mirror of liquid metal that shows the grey sky toward the limb and the sun where it reflects, with fractures and ejecta radiating across the land around it.</p></div>
      <div><b>The rubble overhead</b><p><q>Frozen in orbit like a great gusher of earth that hovers around the planet, shielding the Chasm from the meteor bombardment.</q> A thin veil of debris over the basin with its shadow below, and no craters inside it.</p></div>
      <div><b>Grey skies and dust</b><p><q>Enormous swathes of dirt into the air, dying the sky a dusty grey</q>: a thin grey haze over the day side, thicker toward the edge, high grey decks of dust-cloud drifting over the ground, and pale dust blowing faster than the ground.</p></div>
      <div><b>The bombardment</b><p><q>As Stonera completes its orbit each year, the world crosses through the Jorian Belt, subjecting itself to a planetwide bombardment of asteroids and meteors.</q> Six strikes every two turns, each as its site faces you: a flash that lights the slopes facing it, a little molten rock left glowing, and a plume of dust that rises, spreads and settles.</p></div>
    </div>
  </section>

  <section class="notes">
    <h2>How it is made</h2>
    <p>Built on the same engine as Zolton, Magmuth and Saiphus: flat maps generated from noise slide behind a lens that bends them into a turning globe. The ground and the rubble over the Chasm turn together; the dust blows faster. The strikes are soft windows opened onto maps of the planet's own material.</p>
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
        'BIG': svg('sb', 'big', 'Stonera, turning: a cratered stone giant with a vast chasm of liquid metal'),
        'MID': svg('sm', 'mid', 'Stonera at 150 pixels', with_stars=False, width=512).replace('<svg class="mid"', '<svg class="mid" width="150" height="150"'),
        'SMALL': svg('ss', 'small', 'Stonera at 76 pixels', with_stars=False, width=512).replace('<svg class="small"', '<svg class="small" width="76" height="76"'),
    }
    open(os.path.join(HERE, 'demo.html'), 'w', encoding='utf-8').write(page)
    print('demo', os.path.getsize(os.path.join(HERE, 'demo.html')) // 1024, 'KB')
