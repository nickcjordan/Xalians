const fs = require('node:fs');
const path = require('node:path');
const { gzipSync } = require('node:zlib');

const root = path.resolve(__dirname, '..');
// Main deliberately has no fixed asset-size thresholds (bundleBoundaries.test).
// Compare with the pre-analytics build and enforce the actual loading boundary.
const baseline = { initialBytes: 612646, initialGzipBytes: 191213 };
const manifest = JSON.parse(fs.readFileSync(path.join(root, 'build/.vite/manifest.json'), 'utf8'));
const initial = new Set();
function visit(key) {
  if (initial.has(key)) return;
  initial.add(key);
  for (const imported of manifest[key].imports || []) visit(imported);
}
visit('index.html');
const sdkEntries = Object.entries(manifest).filter(([key]) => key.includes('posthog-js'));
if (sdkEntries.length === 0) throw new Error('Expected a separate lazy PostHog SDK chunk');
if (sdkEntries.some(([key]) => initial.has(key))) throw new Error('PostHog SDK is in the initial import graph');
if ([...initial].some(key => /chronicle\.json|eraKeys/.test(key))) throw new Error('Analytics era validation pulled lore into the initial graph');
function measure(entries) {
  return entries.reduce((size, entry) => {
    const content = fs.readFileSync(path.join(root, 'build', entry.file));
    return { bytes: size.bytes + content.length, gzip: size.gzip + gzipSync(content).length };
  }, { bytes: 0, gzip: 0 });
}
const sizes = {
  initialJavaScript: measure([...initial].map(key => manifest[key])),
  analyticsSdk: measure(sdkEntries.map(([, entry]) => entry)),
};
console.log(JSON.stringify({ ...sizes, initialChange: { bytes: sizes.initialJavaScript.bytes - baseline.initialBytes, gzip: sizes.initialJavaScript.gzip - baseline.initialGzipBytes }, sdkOutsideInitialGraph: true }, null, 2));
