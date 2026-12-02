#!/usr/bin/env node
/**
 * worktrees.js: report on, and optionally delete, the sibling directories
 * that agent worktrees leave behind next to this repo.
 *
 * Usage:
 *   npm run wt              # report only, deletes nothing (the default)
 *   npm run wt -- --prune   # report, then say what --yes would delete
 *   npm run wt -- --prune --yes
 *   npm run wt -- new <slug> [branch]   # cut a fresh worktree off origin/main
 *   npm run wt -- new <slug> --no-install   # explicitly skip npm ci
 *   npm run wt -- remove <slug|path> --yes [--force]
 *
 * `new` is the only sanctioned way to start work in this repo. The reference
 * checkout stays on main; agents make every change in a sibling
 * worktree cut from a just-fetched origin/main. A 769-commit-stale checkout
 * once made a whole verified redesign worthless, which is why this is a
 * command and not a habit.
 *
 * A directory that a stale dev server is still running out of cannot be
 * deleted on Windows, which is what actually blocked this cleanup for days.
 * --yes stops such a process first, but only when its own command line points
 * inside a directory already marked for deletion.
 *
 * Why this script exists at all: `rm -rf` is denied globally on this machine,
 * deliberately, so an agent cannot delete a tree with a typed command. That
 * guard stays. Deletion happens here instead, where every rule below is
 * checked first and is reviewable in the diff.
 *
 * Residue pruning will never delete:
 *   - the reference checkout, or any path that is not a direct sibling
 *     of the current checkout (except its untracked legacy my-app)
 *   - a directory git still lists as a worktree (use `remove` for those)
 *   - a directory that still has a .git entry (a live worktree or clone)
 *   - anything on KEEP (the local art toolkit)
 *   - anything larger than MAX_DELETE_BYTES, without --force
 *   - anything reached through a symlink or a Windows junction: a junctioned
 *     node_modules once ate the shared install when a worktree was removed
 *     through it, so links are unlinked, never followed
 */

const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");

/** Directories that look like worktree residue but are not: keep them. */
const KEEP = new Set([
	// ~23 GB local art toolkit (SDXL, ai-toolkit, GPU telemetry). Nick keeps
	// this for backgrounds, textures and sprites; it is not repo residue.
	"xalians-art",
]);

/** A tree bigger than this is never deleted without --force. */
const MAX_DELETE_BYTES = 2 * 1024 * 1024 * 1024;

const argv = process.argv.slice(2);

/**
 * `npm run wt -- new <slug> [branch]`: cut a fresh worktree for new work.
 *
 * Always branches from a just-fetched origin/main, never from whatever this
 * checkout happens to be sitting on, and always lands as a sibling directory
 * rather than inside the repo: a worktree nested under the repo shows up as
 * untracked in every future status, and its deep node_modules paths defeat
 * Windows deletion.
 */
function createWorktree(rawArgv) {
	const rest = rawArgv.filter((a) => !a.startsWith("--"));
	const slug = rest[1];
	if (!slug || rest.length > 3 || rawArgv.some((arg) => arg.startsWith("--") && arg !== "--no-install")) {
		console.error("Usage: npm run wt -- new <slug> [branch-name] [--no-install]");
		process.exit(1);
	}
	if (!/^[a-z0-9][a-z0-9._-]*$/i.test(slug)) {
		console.error(`Refusing: "${slug}" is not a safe directory suffix.`);
		process.exit(1);
	}
	const branch = rest[2] || slug;

	const root = path.resolve(
		execFileSync("git", ["rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim()
	);
	const git = (...a) => execFileSync("git", a, { cwd: root, encoding: "utf8" }).trim();

	// Do not branch away from uncommitted work in the invoking checkout.
	const dirty = git("status", "--porcelain");
	if (dirty) {
		console.error(
			"Refusing: this checkout has uncommitted changes.\n" +
				dirty.split("\n").slice(0, 10).join("\n") +
				"\n\nCommit the work in this checkout, then retry."
		);
		process.exit(1);
	}

	const dest = path.join(path.dirname(reference), `${path.basename(reference).toLowerCase()}-${slug}`);
	if (fs.existsSync(dest)) {
		console.error(`Refusing: ${dest} already exists.`);
		process.exit(1);
	}

	// Freshness is the whole point: fetch, then branch from the remote ref
	// itself so a stale local main cannot be inherited by accident.
	console.log("Fetching origin...");
	execFileSync("git", ["fetch", "origin", "--prune"], { cwd: root, stdio: "inherit" });

	const base = "origin/main";
	const baseSha = git("rev-parse", "--short", base);

	const exists = (ref) => {
		try {
			git("rev-parse", "--verify", "--quiet", ref);
			return true;
		} catch {
			return false;
		}
	};
	if (exists(`refs/heads/${branch}`)) {
		console.error(
			`Refusing: branch "${branch}" already exists locally.` +
				" Pick another name, or check out the worktree that holds it."
		);
		process.exit(1);
	}

	execFileSync("git", ["worktree", "add", "-b", branch, dest, base], {
		cwd: root,
		stdio: "inherit",
	});

	if (rawArgv.includes("--no-install")) {
		console.log("Dependency installation skipped (--no-install).");
	} else {
		console.log(`Installing dependencies with npm ci in ${dest}...`);
		try {
			// npm's CLI is JavaScript. Launch it directly to avoid PowerShell
			// execution policy and cmd.exe quoting of caller-controlled paths.
			const npmCli = process.env.npm_execpath || (process.platform === "win32"
				? path.join(path.dirname(process.execPath), "node_modules/npm/bin/npm-cli.js") : null);
			execFileSync(npmCli ? process.execPath : "npm", npmCli ? [npmCli, "ci"] : ["ci"], {
				cwd: dest, stdio: "inherit",
			});
			console.log("Dependencies installed (npm ci).");
		} catch (err) {
			console.error(`npm ci failed. Worktree left in place: ${dest}\n${err.message}`);
			process.exit(1);
		}
	}

	console.log(`
Worktree ready: ${dest}`);
	console.log(`Branch "${branch}" off ${base} (${baseSha}).`);
	console.log(`
  cd ${dest}`);
	process.exit(0);
}

const args = new Set(argv);
const PRUNE = args.has("--prune");
const YES = args.has("--yes");
const FORCE = args.has("--force");

const repoRoot = path.resolve(
	execFileSync("git", ["rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim()
);
const parent = path.dirname(repoRoot);

/** Preserve case on platforms with case-sensitive paths. */
const norm = (p) => {
	const resolved = path.resolve(p).replace(/\\/g, "/").replace(/\/$/, "");
	return process.platform === "win32" ? resolved.toLowerCase() : resolved;
};
const inside = (child, root) => norm(child) === norm(root) || norm(child).startsWith(`${norm(root)}/`);
const git = (...args) => execFileSync("git", args, { cwd: repoRoot, encoding: "utf8" });

/** Every path git currently considers a worktree of this repo. */
function registeredWorktrees() {
	const records = [];
	for (const block of git("worktree", "list", "--porcelain", "-z").split("\0\0")) {
		const fields = block.split("\0");
		const entry = fields.find((line) => line.startsWith("worktree "));
		if (!entry) continue;
		records.push({
			path: path.resolve(entry.slice(9)),
			branch: fields.find((line) => line.startsWith("branch "))?.slice(7),
			locked: fields.some((line) => line === "locked" || line.startsWith("locked ")),
		});
	}
	return records;
}

const worktrees = registeredWorktrees();
const registered = new Set(worktrees.map((entry) => norm(entry.path)));
// Git lists the main checkout first, even when invoked from a linked checkout.
const reference = worktrees[0].path;
const protectedRoots = worktrees.map((entry) => {
	let resolved = entry.path;
	try { resolved = fs.realpathSync(entry.path); } catch { /* stale registration */ }
	return { ...entry, resolved };
});

function entryExists(target) {
	try { fs.lstatSync(target); return true; } catch (err) {
		if (err.code === "ENOENT") return false;
		throw err;
	}
}

function overlapsCheckout(target, allowInsideCurrent = false) {
	const actual = fs.realpathSync(target);
	return protectedRoots.some((entry) =>
		inside(entry.path, target) || inside(entry.resolved, actual) ||
		(!(allowInsideCurrent && norm(entry.path) === norm(repoRoot)) && inside(actual, entry.resolved))
	);
}

function unlinkLink(target) {
	try { fs.rmdirSync(target); } catch { fs.unlinkSync(target); }
}

/** Inspect the entire tree before deleting anything. Never open a linked directory. */
function inspectLinks(target) {
	const links = [];
	const stack = [target];
	while (stack.length) {
		const current = stack.pop();
		const st = fs.lstatSync(current);
		if (st.isSymbolicLink()) {
			const destination = fs.readlinkSync(current);
			let resolved = path.resolve(path.dirname(current), destination);
			try { resolved = fs.realpathSync(current); } catch { /* dangling link */ }
			const protectedRoot = protectedRoots.find((entry) =>
				norm(entry.path) !== norm(target) &&
				(inside(resolved, entry.resolved) || inside(resolved, entry.path))
			);
			const warning = protectedRoot
				? ` [PROTECTED ${norm(protectedRoot.path) === norm(reference) ? "reference checkout" : "registered worktree"}: ${protectedRoot.path}]`
				: "";
			console.log(`  link ${current} -> ${destination}${warning}`);
			links.push(current);
		} else if (st.isDirectory()) {
			for (const name of fs.readdirSync(current)) stack.push(path.join(current, name));
		}
	}
	return links;
}

/** NUL status preserves spaces, quoted names, and both sides of renames. */
function statusEntries(checkout, untracked = "all") {
	const fields = execFileSync("git", ["-C", checkout, "status", "--porcelain=v1", "-z", `--untracked-files=${untracked}`], {
		encoding: "utf8", env: { ...process.env, GIT_OPTIONAL_LOCKS: "0" },
	}).split("\0");
	const entries = [];
	for (let i = 0; i < fields.length; i += 1) {
		if (!fields[i]) continue;
		const code = fields[i].slice(0, 2);
		entries.push({ code, path: fields[i].slice(3) });
		if (/[RC]/.test(code)) i += 1;
	}
	return entries;
}

function referenceDeletions() {
	return new Set(statusEntries(reference, "no").filter((entry) => entry.code.includes("D")).map((entry) => entry.path));
}

function guardReference(action) {
	const before = referenceDeletions();
	try { return action(); } finally {
		const deleted = [...referenceDeletions()].filter((name) => !before.has(name));
		if (deleted.length) {
			throw new Error(`DANGER: NEWLY DELETED TRACKED FILES IN REFERENCE CHECKOUT ${reference}:\n${deleted.join("\n")}\nSTOP. Do not remove any more worktrees.`);
		}
	}
}

function stripLinks(links) {
	for (const link of links) {
		// Fail closed if the entry changed since inspection.
		if (!fs.lstatSync(link).isSymbolicLink()) throw new Error(`Link changed during removal: ${link}`);
		unlinkLink(link);
	}
}

function removeWorktree(rawArgv) {
	const positional = rawArgv.filter((arg) => !arg.startsWith("--"));
	if (positional.length !== 2 || rawArgv.some((arg) => arg.startsWith("--") && !["--yes", "--force"].includes(arg))) {
		throw new Error("Usage: npm run wt -- remove <slug|path> --yes [--force]");
	}
	const requested = positional[1];
	const paths = new Set([norm(path.resolve(requested))]);
	if (!/[\\/]/.test(requested)) {
		paths.add(norm(path.join(path.dirname(reference), `${path.basename(reference).toLowerCase()}-${requested}`)));
	}
	const matches = worktrees.filter((entry) => paths.has(norm(entry.path)));
	if (matches.length !== 1) throw new Error(`Refusing: ${requested} is not one unambiguous registered worktree of this repo.`);
	const target = matches[0];
	if (norm(target.path) === norm(reference)) throw new Error("Refusing: cannot remove the reference checkout.");
	if (inside(repoRoot, target.path)) throw new Error("Refusing: run removal from a different worktree, outside the target.");
	if (target.locked) throw new Error("Refusing: worktree is locked. Resolve its lock before removal.");
	if (fs.lstatSync(target.path).isSymbolicLink()) throw new Error("Refusing: worktree root is a link.");
	const actual = fs.realpathSync(target.path);
	if (protectedRoots.some((entry) => norm(entry.path) !== norm(target.path) &&
		(inside(entry.resolved, actual) || inside(actual, entry.resolved)))) {
		throw new Error("Refusing: resolved removal path overlaps another registered checkout.");
	}
	// A stale registration can name a replacement directory. Never let Git's
	// failure turn that replacement into an unchecked recursive fallback.
	const identity = (checkout, field) => fs.realpathSync(execFileSync("git", ["-C", checkout, "rev-parse", "--path-format=absolute", field], { encoding: "utf8" }).trim());
	if (norm(identity(target.path, "--show-toplevel")) !== norm(actual) ||
		norm(identity(target.path, "--git-common-dir")) !== norm(identity(repoRoot, "--git-common-dir"))) {
		throw new Error("Refusing: registered path no longer identifies this repo's worktree.");
	}
	const status = statusEntries(target.path);
	const tracked = status.filter((entry) => entry.code !== "??");
	const untracked = status.filter((entry) => entry.code === "??");
	console.log(`Remove registered worktree: ${target.path}`);
	for (const entry of tracked) console.log(`  tracked change ${entry.code} ${entry.path}`);
	for (const entry of untracked) console.log(`  untracked (will be deleted): ${entry.path}`);
	if (tracked.length && !FORCE) throw new Error("Refusing: uncommitted tracked changes. Pass --force to discard them.");
	const links = inspectLinks(target.path);
	if (!YES) {
		console.log("Dry run. Re-run with --yes to unlink the reported links and delete this worktree, including untracked and ignored files.");
		return;
	}
	guardReference(() => {
		stripLinks(links);
		// Links, including tracked symlinks, are gone before Git can recurse.
		try { git("worktree", "remove", "--force", "--", target.path); } catch (err) {
			console.error(`git worktree remove failed; removing leftovers safely: ${err.message}`);
		}
		if (entryExists(target.path)) removeTree(target.path);
		git("worktree", "prune");
		if (registeredWorktrees().some((entry) => norm(entry.path) === norm(target.path))) {
			throw new Error(`Worktree registration remains: ${target.path}`);
		}
	});
	console.log(`Removed worktree: ${target.path}`);
	if (target.branch?.startsWith("refs/heads/")) {
		const branch = target.branch.slice(11);
		try {
			git("merge-base", "--is-ancestor", target.branch, "refs/remotes/origin/main");
		} catch {
			console.log(`Kept branch "${branch}": not verified merged into origin/main.`);
			return;
		}
		try { git("branch", "-d", "--", branch); console.log(`Deleted merged branch "${branch}".`); }
		catch { console.log(`Kept merged branch "${branch}": Git declined branch deletion.`); }
	}
}

/**
 * PIDs of processes running out of `dir`, found by their command line. Windows
 * only; elsewhere deleting a directory out from under a process is allowed and
 * the question does not arise.
 */
function processesUnder(dir) {
	if (process.platform !== "win32") return [];
	// PowerShell -like takes the path as written; a single quote is doubled.
	const needle = path.resolve(dir).replace(/'/g, "''");
	const script =
		// The query itself carries the path on its own command line: skip it.
		`Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*${needle}*'` +
		" -and $_.CommandLine -notlike '*Get-CimInstance Win32_Process*' }" +
		' | ForEach-Object { "$($_.ProcessId)|$($_.Name)" }';
	try {
		const out = execFileSync("powershell", ["-NoProfile", "-Command", script], {
			encoding: "utf8",
			stdio: ["ignore", "pipe", "ignore"],
		});
		return out
			.split(/\r?\n/)
			.map((line) => line.trim())
			.filter(Boolean)
			.map((line) => {
				const [pid, name] = line.split("|");
				return { pid: Number(pid), name };
			})
			.filter((p) => Number.isFinite(p.pid) && p.pid !== process.pid);
	} catch {
		return [];
	}
}

/**
 * Size and newest mtime of a tree. Does not follow links, and gives up
 * politely on anything unreadable rather than throwing.
 */
function measure(dir) {
	let bytes = 0;
	let newest = 0;
	const root = fs.lstatSync(dir);
	if (root.isSymbolicLink()) return { bytes: 0, newest: root.mtimeMs };
	if (!root.isDirectory()) return { bytes: root.size, newest: root.mtimeMs };
	const stack = [dir];
	while (stack.length) {
		const current = stack.pop();
		let entries;
		try {
			entries = fs.readdirSync(current, { withFileTypes: true });
		} catch {
			continue;
		}
		for (const entry of entries) {
			const full = path.join(current, entry.name);
			if (entry.isSymbolicLink()) continue;
			if (entry.isDirectory()) {
				stack.push(full);
				continue;
			}
			try {
				const st = fs.statSync(full);
				bytes += st.size;
				if (st.mtimeMs > newest) newest = st.mtimeMs;
			} catch {
				/* vanished or locked; not worth failing the report over */
			}
		}
	}
	return { bytes, newest };
}

/**
 * rmdir, retried. On Windows an antivirus scan or a search indexer holds a
 * brief handle on a directory that was just emptied, and the call comes back
 * EBUSY or ENOTEMPTY for a few hundred milliseconds.
 */
function rmdirPatiently(target) {
	for (let attempt = 0; ; attempt += 1) {
		try {
			fs.rmdirSync(target);
			return;
		} catch (err) {
			const transient = err.code === "EBUSY" || err.code === "ENOTEMPTY" || err.code === "EPERM";
			if (!transient || attempt >= 9) throw err;
			execFileSync(process.execPath, ["-e", `setTimeout(()=>{}, ${100 * (attempt + 1)})`]);
		}
	}
}

/** Delete a tree without following symlinks or junctions. */
function removeTree(target) {
	const st = fs.lstatSync(target);
	if (st.isSymbolicLink()) {
		unlinkLink(target);
		return;
	}
	if (!st.isDirectory()) {
		fs.unlinkSync(target);
		return;
	}
	for (const entry of fs.readdirSync(target, { withFileTypes: true })) {
		removeTree(path.join(target, entry.name));
	}
	rmdirPatiently(target);
}

const human = (bytes) => {
	const units = ["B", "KB", "MB", "GB"];
	let n = bytes;
	let i = 0;
	while (n >= 1024 && i < units.length - 1) {
		n /= 1024;
		i += 1;
	}
	return `${n < 10 && i > 0 ? n.toFixed(1) : Math.round(n)}${units[i]}`;
};

const days = (ms) => (ms ? Math.round((Date.now() - ms) / 86400000) : null);

function classify(name) {
	const full = path.join(parent, name);
	const keyed = norm(full);

	if (keyed === norm(repoRoot)) return { verdict: "keep", why: "this repo" };
	if (KEEP.has(name.toLowerCase())) return { verdict: "keep", why: "on the keep list" };
	if (registered.has(keyed)) return { verdict: "keep", why: "a registered worktree" };

	let st;
	try {
		st = fs.lstatSync(full);
	} catch {
		return null;
	}
	if (st.isSymbolicLink()) return { verdict: "keep", why: "a link, not a directory" };
	if (!st.isDirectory()) return { verdict: "stray", why: "a loose file" };
	if (overlapsCheckout(full)) return { verdict: "keep", why: "overlaps a registered worktree" };
	if (entryExists(path.join(full, ".git"))) {
		return { verdict: "keep", why: "still has a .git entry" };
	}
	return { verdict: "orphan", why: "no .git, git does not list it" };
}

function reportResidue() {
	const candidates = fs
		.readdirSync(parent)
		.filter((name) => /^xalians[-.]/i.test(name))
		.sort();

	const rows = [];
	for (const name of candidates) {
		const verdict = classify(name);
		if (!verdict) continue;
		const full = path.join(parent, name);
		const size = verdict.verdict === "keep" ? null : measure(full);
		rows.push({ name, full, size, ...verdict });
	}

	/**
	 * Every worktree cut before the apps/web rename still carries a my-app
	 * directory that git no longer tracks: a stale build, a stale node_modules and
	 * whatever a dev server left in it. It is residue by the same test as the
	 * orphan directories above, so it is offered here too.
	 */
	const legacyApp = path.join(repoRoot, "my-app");
	if (entryExists(legacyApp)) {
		const tracked = execFileSync("git", ["ls-files", "my-app"], {
			cwd: repoRoot,
			encoding: "utf8",
		}).trim();
		const linked = fs.lstatSync(legacyApp).isSymbolicLink();
		if (!tracked && (linked || (!overlapsCheckout(legacyApp, true) && !entryExists(path.join(legacyApp, ".git"))))) {
			rows.push({
				name: "my-app (in this worktree)",
				full: legacyApp,
				size: measure(legacyApp),
				verdict: "orphan",
				why: "pre-rename residue, untracked",
			});
		}
	}

	// Reports include every link, even in a dry run. Inspect all candidates before
	// the first unlink, so unreadable entries fail closed without partial deletion.
	for (const row of rows) {
		if (row.verdict !== "keep") row.links = inspectLinks(row.full);
	}

	const width = Math.max(...rows.map((r) => r.name.length), 4);
	console.log(`Worktree residue beside ${repoRoot}\n`);
	for (const r of rows) {
		const size = r.size ? human(r.size.bytes).padStart(7) : "      -";
		const age = r.size && r.size.newest ? `${days(r.size.newest)}d` : "-";
		const mark = r.verdict === "orphan" ? "DELETE " : r.verdict === "stray" ? "DELETE " : "keep   ";
		console.log(`  ${mark} ${r.name.padEnd(width)}  ${size}  last touched ${age.padStart(5)}  ${r.why}`);
	}

	const doomed = rows.filter((r) => r.verdict === "orphan" || r.verdict === "stray");
	for (const r of doomed) r.holders = processesUnder(r.full);
	for (const r of doomed) {
		for (const h of r.holders) {
			console.log(`          ${r.name}: held by ${h.name} pid ${h.pid}, stopped by --yes`);
		}
	}
	const total = doomed.reduce((sum, r) => sum + (r.size ? r.size.bytes : 0), 0);
	const oversize = doomed.filter((r) => r.size && r.size.bytes > MAX_DELETE_BYTES);

	console.log(
		`\n${doomed.length} removable, ${human(total)} total; ${rows.length - doomed.length} kept.`
	);

	if (!PRUNE) {
		console.log("Report only. Add --prune to see what would go, then --yes to do it.");
		process.exit(0);
	}

	if (oversize.length && !FORCE) {
		for (const r of oversize) {
			console.error(
				`\nRefusing: ${r.name} is ${human(r.size.bytes)}, over the ${human(MAX_DELETE_BYTES)} ceiling.` +
					" Add it to KEEP if it is not residue, or pass --force if it really is."
			);
		}
		process.exit(1);
	}

	if (!YES) {
		console.log("Dry run. Re-run with --yes to delete the rows marked DELETE.");
		process.exit(0);
	}

	let removed = 0;
	for (const r of doomed) {
		for (const h of r.holders) {
			try {
				process.kill(h.pid);
				console.log(`  stopped ${h.name} pid ${h.pid} (running out of ${r.name})`);
			} catch (err) {
				console.error(`  could not stop pid ${h.pid}: ${err.message}`);
			}
		}
		try {
			guardReference(() => {
				stripLinks(r.links);
				if (entryExists(r.full)) removeTree(r.full);
			});
			removed += 1;
			console.log(`  removed ${r.name}`);
		} catch (err) {
			console.error(`  FAILED  ${r.name}: ${err.message}`);
			// A failed deletion or reference guard stops this batch immediately.
			throw err;
		}
	}
	execFileSync("git", ["worktree", "prune"], { stdio: "inherit" });
	console.log(`\nRemoved ${removed} of ${doomed.length}. Reclaimed up to ${human(total)}.`);
}

try {
	if (argv[0] === "new") createWorktree(argv);
	else if (argv[0] === "remove") removeWorktree(argv);
	else if (argv.some((arg) => !["--prune", "--yes", "--force"].includes(arg))) {
		throw new Error("Usage: npm run wt -- new <slug> [branch] [--no-install] | remove <slug|path> [--yes] [--force] | [--prune --yes --force]");
	} else reportResidue();
} catch (err) {
	console.error(err.message);
	process.exitCode = 1;
}
