// node art/planets/tools/snap.cjs <svg-or-html file> <out-prefix> <size> t1 t2 ...
// Paused frames of the file's first <svg> at the given times (seconds), written to <out-prefix>-t<t>.png.
const path = require('path');
const { chromium } = require(require.resolve('playwright-core', { paths: [path.join(__dirname, '..', '..', '..', 'apps/web')] }));
const [file, prefix, size, ...ts] = process.argv.slice(2);
(async () => {
	const b = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe' });
	const p = await b.newPage({ viewport: { width: +size, height: +size } });
	const errs = [];
	p.on('pageerror', (e) => errs.push(String(e)));
	p.on('console', (m) => m.type() === 'error' && errs.push(m.text()));
	await p.goto('file:///' + path.resolve(file).split(path.sep).join('/'));
	await p.waitForTimeout(800);
	for (const t of ts) {
		await p.evaluate((t) => { const s = document.querySelector('svg'); s.pauseAnimations(); s.setCurrentTime(+t); }, t);
		await p.waitForTimeout(250);
		await p.screenshot({ path: `${prefix}-t${t}.png` });
	}
	console.log(JSON.stringify({ errors: errs }));
	await b.close();
})();
