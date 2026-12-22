#!/usr/bin/env node
// usage: node session_usage.cjs <session.jsonl | project-folder> [--from ISO] [--to ISO] [--json]
//
// What a Claude Code session spent, and on what. Reads the transcript only.
// For a project folder it reports every session file changed inside the window.
//
// The number that matters is "context per turn": every turn re-reads the whole
// conversation, so a session that sits at 270k tokens pays 270k for each wake-up,
// each log read and each image it opens. The report flags a median above 200k. A fresh session in this repo already starts at about 85k to 95k.
const fs = require('fs'), path = require('path'), readline = require('readline');

const args = process.argv.slice(2);
const target = args[0];
const opt = (name) => { const i = args.indexOf(name); return i < 0 ? null : args[i + 1]; };
const from = opt('--from') || '', to = opt('--to') || '9999', asJson = args.includes('--json');
if (!target) { console.error('usage: node session_usage.cjs <session.jsonl | project-folder> [--from ISO] [--to ISO] [--json]'); process.exit(2); }

function files(p) {
  if (fs.statSync(p).isFile()) return [p];
  const since = from ? new Date(from) : new Date(0);
  return fs.readdirSync(p).filter((f) => f.endsWith('.jsonl')).map((f) => path.join(p, f))
    .filter((f) => fs.statSync(f).mtime >= since);
}

function causeOf(message) {
  const c = message.content;
  if (Array.isArray(c) && c.some((x) => x.type === 'tool_result')) return 'tool result';
  const text = typeof c === 'string' ? c : Array.isArray(c) ? c.map((x) => (x.type === 'text' ? x.text : '')).join(' ') : '';
  if (/task-notification|task_notification/i.test(text.slice(0, 600))) return 'background event';
  if (/^\s*<system-reminder/.test(text)) return 'system';
  return 'person';
}

async function measure(file) {
  const seen = new Set(), tools = {}, byCause = {}, ctx = [];
  let turns = 0, out = 0, cacheWrite = 0, cacheRead = 0, images = 0, compacts = 0, first = '', last = '', cause = 'person';
  const lines = readline.createInterface({ input: fs.createReadStream(file), crlfDelay: Infinity });
  for await (const line of lines) {
    let o; try { o = JSON.parse(line); } catch { continue; }
    const ts = o.timestamp || '';
    if (ts && (ts < from || ts > to)) continue;
    if (o.isCompactSummary || o.type === 'summary') compacts++;
    const m = o.message; if (!m) continue;
    if (ts) { first = first || ts; last = ts; }
    if (o.type === 'user') {
      cause = causeOf(m);
      if (Array.isArray(m.content)) for (const c of m.content) if (c.type === 'tool_result' && Array.isArray(c.content)) for (const k of c.content) if (k.type === 'image') images++;
    }
    if (o.type !== 'assistant') continue;
    for (const c of m.content || []) if (c.type === 'tool_use') tools[c.name] = (tools[c.name] || 0) + 1;
    if (!m.usage || seen.has(m.id)) continue;
    seen.add(m.id); turns++;
    const u = m.usage, size = (u.input_tokens || 0) + (u.cache_read_input_tokens || 0) + (u.cache_creation_input_tokens || 0);
    out += u.output_tokens || 0; cacheWrite += u.cache_creation_input_tokens || 0; cacheRead += u.cache_read_input_tokens || 0;
    ctx.push(size); byCause[cause] = byCause[cause] || { turns: 0, tokens: 0 }; byCause[cause].turns++; byCause[cause].tokens += size;
  }
  ctx.sort((a, b) => a - b);
  const q = (p) => (ctx.length ? ctx[Math.min(ctx.length - 1, Math.floor(ctx.length * p))] : 0);
  return { file: path.basename(file), first, last, turns, outputTokens: out, cacheWriteTokens: cacheWrite, cacheReadTokens: cacheRead,
    contextRead: ctx.reduce((a, b) => a + b, 0), contextPerTurn: { p10: q(0.1), median: q(0.5), p90: q(0.9), max: q(1) },
    byCause, images, compactions: compacts, tools };
}

const M = (n) => (n / 1e6).toFixed(n < 1e7 ? 2 : 0) + 'M';
const K = (n) => Math.round(n / 1000) + 'k';

(async () => {
  const results = [];
  for (const f of files(target)) { const r = await measure(f); if (r.turns) results.push(r); }
  if (asJson) { console.log(JSON.stringify(results, null, 1)); return; }
  for (const r of results) {
    console.log(`${r.file}  ${r.first.slice(0, 16)} to ${r.last.slice(0, 16)}`);
    console.log(`  turns ${r.turns}   output ${M(r.outputTokens)}   cache writes ${M(r.cacheWriteTokens)}   cache reads ${M(r.cacheReadTokens)}`);
    const c = r.contextPerTurn;
    console.log(`  context per turn: median ${K(c.median)} (p10 ${K(c.p10)}, p90 ${K(c.p90)}, max ${K(c.max)})   total context read ${M(r.contextRead)}`);
    console.log('  context read by what caused the turn: ' + Object.entries(r.byCause).sort((a, b) => b[1].tokens - a[1].tokens)
      .map(([k, v]) => `${k} ${M(v.tokens)} in ${v.turns} turns`).join('; '));
    console.log(`  images opened ${r.images}   compactions ${r.compactions}`);
    console.log('  tool calls: ' + Object.entries(r.tools).sort((a, b) => b[1] - a[1]).slice(0, 8).map(([k, v]) => `${k.replace(/^mcp__.*__/, '')} ${v}`).join(', '));
    if (c.median > 200000) console.log(`  FLAG median context is ${K(c.median)}. Hand off to a fresh session (art/studio/orchestrate/README.md, rule 4).`);
  }
  if (!results.length) console.log('no turns in the window');
})();
