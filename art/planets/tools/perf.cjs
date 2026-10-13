const path = require('path'); const fs = require('fs'); const { chromium } = require(require.resolve('playwright-core', { paths: [path.join(__dirname, '..', '..', '..', 'apps/web')] }));
// node art/planets/tools/perf.cjs <planet.svg>...: steps each planet's clock 80 times and reports frame times (median, slowest tenth, worst). T0=<s> starts the clock there.
(async () => {
  const b = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe', args: ['--enable-gpu-rasterization'] });
  for (const f of process.argv.slice(2)) {
    const p = await b.newPage({ viewport: { width: 700, height: 700 } });
    await p.setContent('<style>body{margin:0;background:#000}svg{width:660px;height:660px;display:block}</style>' + fs.readFileSync(f, 'utf8'));
    await p.waitForTimeout(1500); await p.evaluate((t0) => { window.T0 = t0; }, +(process.env.T0 || 0));
    const r = await p.evaluate(async () => {
      const s = document.querySelector('svg'); s.pauseAnimations();
      const raf = () => new Promise((res) => requestAnimationFrame(res));
      let t = +(window.T0 || 0); const ds = [];
      for (let i = 0; i < 80; i++) { const a = performance.now(); t += 0.25; s.setCurrentTime(t); await raf(); await raf(); ds.push(performance.now() - a); }
      ds.sort((x, y) => x - y);
      return { median: ds[40].toFixed(1), p90: ds[72].toFixed(1), max: ds[79].toFixed(1) };
    });
    console.log(path.basename(path.dirname(f)), JSON.stringify(r));
    await p.close();
  }
  await b.close();
})();
