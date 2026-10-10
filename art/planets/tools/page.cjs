// node art/planets/tools/page.cjs <demo.html> <out-prefix>: the demo page at 1366 and 390 px, console errors and side scroll
const path = require('path');
const { chromium } = require(require.resolve('playwright-core', { paths: [path.join(__dirname, '..', '..', '..', 'apps/web')] }));
const [file, prefix] = process.argv.slice(2);
(async () => {
	const b = await chromium.launch({ executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe' });
	const out = {};
	for (const [tag, w, h, m] of [['wide', 1366, 900, false], ['phone', 390, 844, true]]) {
		const ctx = await b.newContext({ viewport: { width: w, height: h }, isMobile: m });
		const p = await ctx.newPage();
		const errs = [];
		p.on('pageerror', (e) => errs.push(String(e)));
		p.on('console', (msg) => msg.type() === 'error' && errs.push(msg.text()));
		await p.goto('file:///' + path.resolve(file).split(path.sep).join('/'));
		await p.waitForTimeout(3000);
		await p.screenshot({ path: `${prefix}-${tag}.png`, fullPage: false });
		const ox = await p.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
		out[tag] = { errors: errs, overflowX: ox };
		await ctx.close();
	}
	console.log(JSON.stringify(out));
	await b.close();
})();
