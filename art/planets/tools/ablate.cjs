// node art/planets/tools/ablate.cjs <planet.svg>: frame time (median and slowest tenth over 60 steps) with each lyr-* piece hidden in
// turn, to find which piece makes playback heavy
const path = require('path'); const fs = require('fs'); const { chromium } = require(require.resolve('playwright-core', { paths: [path.join(__dirname, '..', '..', '..', 'apps/web')] }));
(async () => {
  const f = process.argv[2];
  const src = fs.readFileSync(f, 'utf8');
  const classes = [...new Set([...src.matchAll(/class="(lyr-[\w-]+)"/g)].map((m) => m[1]))];
  const b = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe' });
  const p = await b.newPage({ viewport: { width: 700, height: 700 } });
  for (const hide of [null, ...classes, 'ALL']) {
    const css = hide === 'ALL' ? classes.map((c) => '.' + c).join(',') + '{display:none}' : hide ? '.' + hide + '{display:none}' : '';
    await p.setContent('<style>body{margin:0;background:#000}svg{width:660px;height:660px;display:block}' + css + '</style>' + src);
    await p.waitForTimeout(800);
    const r = await p.evaluate(async () => {
      const s = document.querySelector('svg'); s.pauseAnimations();
      const raf = () => new Promise((res) => requestAnimationFrame(res));
      let t = 0; const ds = [];
      for (let i = 0; i < 60; i++) { const a = performance.now(); t += 0.4; s.setCurrentTime(t); await raf(); await raf(); ds.push(performance.now() - a); }
      ds.sort((x, y) => x - y);
      return [ds[30].toFixed(1), ds[54].toFixed(1)];
    });
    console.log((hide || 'all shown').padEnd(16), r.join('  '));
  }
  await b.close();
})();
