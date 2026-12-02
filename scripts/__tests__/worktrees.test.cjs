const { test } = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync, spawnSync } = require("node:child_process");

const project = path.resolve(__dirname, "../..");
const script = path.join(project, "scripts/worktrees.js");
const scratch = path.join(project, "untracked/worktrees-tests");
fs.mkdirSync(scratch, { recursive: true });

// Test cleanup has the same no-follow contract, and can only touch this scratch.
function clean(target) {
	assert.ok(path.resolve(target).startsWith(`${scratch}${path.sep}`));
	const st = fs.lstatSync(target);
	if (st.isSymbolicLink()) {
		try { fs.rmdirSync(target); } catch { fs.unlinkSync(target); }
	} else if (st.isDirectory()) {
		for (const name of fs.readdirSync(target)) clean(path.join(target, name));
		fs.rmdirSync(target);
	} else fs.unlinkSync(target);
}

function fixture(t, { lock = true } = {}) {
	const root = fs.mkdtempSync(path.join(scratch, "run-"));
	t.after(() => clean(root));
	const reference = path.join(root, "xalians");
	fs.mkdirSync(reference);
	const env = { ...process.env, NPM_CONFIG_CACHE: path.join(root, "npm-cache"),
		NPM_CONFIG_AUDIT: "false", NPM_CONFIG_FUND: "false", NPM_CONFIG_UPDATE_NOTIFIER: "false",
		TMP: root, TEMP: root, TMPDIR: root };
	const git = (...args) => execFileSync("git", args, { cwd: reference, encoding: "utf8", env, stdio: ["ignore", "pipe", "pipe"] }).trim();
	const write = (name, content) => {
		fs.mkdirSync(path.dirname(path.join(reference, name)), { recursive: true });
		fs.writeFileSync(path.join(reference, name), content);
	};
	git("init", "-b", "main");
	git("config", "user.name", "Worktree Test");
	git("config", "user.email", "worktree-test@example.invalid");
	write(".gitignore", "node_modules/\n");
	write("package.json", JSON.stringify({ name: "worktree-fixture", version: "1.0.0", private: true }));
	if (lock) write("package-lock.json", JSON.stringify({ name: "worktree-fixture", version: "1.0.0", lockfileVersion: 3,
		packages: { "": { name: "worktree-fixture", version: "1.0.0" } } }));
	for (let i = 0; i < 40; i += 1) write(`apps/web/nested/file-${i}.txt`, `reference file ${i}\n`);
	git("add", ".");
	git("commit", "-m", "Fixture");
	git("update-ref", "refs/remotes/origin/main", "HEAD");
	write("node_modules/keep.txt", "reference install\n");
	// Model the workspace link involved in the incident, entirely inside scratch.
	fs.symlinkSync(path.join(reference, "apps/web"), path.join(reference, "node_modules/xalians"), process.platform === "win32" ? "junction" : "dir");
	const expected = new Map(git("ls-files", "-z").split("\0").filter(Boolean).map((name) => [name, fs.readFileSync(path.join(reference, name))]));
	expected.set("node_modules/keep.txt", Buffer.from("reference install\n"));
	const intact = () => {
		for (const [name, content] of expected) assert.deepEqual(fs.readFileSync(path.join(reference, name)), content, name);
		assert.equal(fs.lstatSync(path.join(reference, "node_modules/xalians")).isSymbolicLink(), true);
		assert.equal(git("status", "--porcelain"), "");
	};
	const add = (slug = "target") => {
		const target = path.join(root, `xalians-${slug}`);
		git("worktree", "add", "-b", slug, target);
		return target;
	};
	const link = (target, destination = path.join(reference, "node_modules"), name = "node_modules") => {
		const full = path.join(target, name);
		fs.mkdirSync(path.dirname(full), { recursive: true });
		fs.symlinkSync(destination, full, process.platform === "win32" ? "junction" : "dir");
		return full;
	};
	const run = (args, options = {}) => {
		const result = spawnSync(process.execPath, [script, ...args], { cwd: reference, encoding: "utf8", env, ...options });
		assert.ifError(result.error);
		return { ...result, output: result.stdout + result.stderr };
	};
	const remote = () => {
		git("clone", "--bare", reference, path.join(root, "origin.git"));
		git("remote", "add", "origin", path.join(root, "origin.git"));
	};
	const preload = (source) => {
		const file = path.join(root, "preload.cjs");
		fs.writeFileSync(file, source);
		return { ...env, NODE_OPTIONS: `--require="${file.replace(/\\/g, "/")}"` };
	};
	return { root, reference, git, write, intact, add, link, run, remote, preload, env };
}

test("remove strips nested junctions before Git deletion and preserves every reference file", (t) => {
	const f = fixture(t);
	const target = f.add();
	f.link(target);
	f.link(target, f.reference, "deep/nested/reference");
	const other = f.add("other");
	const otherFile = path.join(other, "local.txt");
	fs.writeFileSync(otherFile, "other checkout");
	f.link(target, other, "deep/other");
	const result = f.run(["remove", "target", "--yes"]);
	assert.equal(result.status, 0, result.output);
	assert.match(result.output, /PROTECTED reference checkout/);
	assert.match(result.output, /PROTECTED registered worktree/);
	assert.equal(fs.existsSync(target), false);
	assert.equal(fs.readFileSync(otherFile, "utf8"), "other checkout");
	assert.doesNotMatch(f.git("worktree", "list"), /xalians-target/);
	assert.equal(f.git("branch", "--list", "target"), "");
	f.intact();
});

test("prune strips junctions in unregistered residue and preserves every reference file", (t) => {
	const f = fixture(t);
	const target = path.join(f.root, "xalians-residue");
	fs.mkdirSync(target);
	f.link(target);
	f.link(target, f.reference, "deep/reference");
	const dry = f.run(["--prune"]);
	assert.equal(dry.status, 0, dry.output);
	assert.match(dry.output, /PROTECTED reference checkout/);
	assert.equal(fs.lstatSync(path.join(target, "node_modules")).isSymbolicLink(), true);
	const result = f.run(["--prune", "--yes"]);
	assert.equal(result.status, 0, result.output);
	assert.equal(fs.existsSync(target), false);
	f.intact();
});

test("prune unlinks a legacy my-app root junction without failing or following it", (t) => {
	const f = fixture(t);
	const legacy = f.link(f.reference, f.reference, "my-app");
	const result = f.run(["--prune", "--yes"]);
	assert.equal(result.status, 0, result.output);
	assert.equal(fs.existsSync(legacy), false);
	f.intact();
});

test("prune preserves clones in legacy my-app and registered worktrees inside residue", (t) => {
	const f = fixture(t);
	const legacy = path.join(f.reference, "my-app");
	fs.mkdirSync(legacy);
	fs.writeFileSync(path.join(legacy, ".git"), "preserve this clone");
	const holder = path.join(f.root, "xalians-holder");
	const nested = path.join(holder, "nested");
	f.git("worktree", "add", "-b", "nested", nested);
	const result = f.run(["--prune", "--yes"]);
	assert.equal(result.status, 0, result.output);
	assert.equal(fs.existsSync(path.join(legacy, ".git")), true);
	assert.equal(fs.existsSync(path.join(nested, "package.json")), true);
	clean(legacy);
	f.intact();
});

test("remove rejects an ancestor junction that redirects registration inside reference", (t) => {
	const f = fixture(t);
	const holder = path.join(f.root, "xalians-holder");
	const target = path.join(holder, "target");
	f.git("worktree", "add", "-b", "target", target);
	fs.renameSync(holder, path.join(f.root, "saved"));
	f.write("victim/target/keep.txt", "tracked reference victim");
	f.git("add", "victim");
	f.git("commit", "-m", "Reference victim");
	fs.symlinkSync(path.join(f.reference, "victim"), holder, process.platform === "win32" ? "junction" : "dir");
	const result = f.run(["remove", target, "--yes", "--force"]);
	assert.equal(result.status, 1, result.output);
	assert.match(result.output, /resolved removal path overlaps/);
	assert.equal(fs.readFileSync(path.join(f.reference, "victim/target/keep.txt"), "utf8"), "tracked reference victim");
	f.intact();
});

test("remove rejects a replacement directory behind a stale registration", (t) => {
	const f = fixture(t);
	const target = f.add();
	fs.renameSync(target, path.join(f.root, "saved"));
	fs.mkdirSync(target);
	fs.writeFileSync(path.join(target, "keep.txt"), "replacement data");
	const result = f.run(["remove", "target", "--yes", "--force"]);
	assert.equal(result.status, 1, result.output);
	assert.equal(fs.readFileSync(path.join(target, "keep.txt"), "utf8"), "replacement data");
	f.intact();
});

test("remove unlinks dangling links without attempting to follow their targets", (t) => {
	const f = fixture(t);
	const target = f.add();
	f.link(target, path.join(f.root, "missing"), "deep/dangling");
	const result = f.run(["remove", "target", "--yes"]);
	assert.equal(result.status, 0, result.output);
	assert.match(result.output, /deep[\\/]dangling ->/);
	assert.equal(fs.existsSync(target), false);
	f.intact();
});

test("remove requires --yes, reports untracked files, and leaves links untouched on dry run", (t) => {
	const f = fixture(t);
	const target = f.add();
	const link = f.link(target);
	fs.writeFileSync(path.join(target, "notes.txt"), "untracked");
	const result = f.run(["remove", "target"]);
	assert.equal(result.status, 0, result.output);
	assert.match(result.output, /untracked \(will be deleted\): notes.txt/);
	assert.match(result.output, /--yes/);
	assert.equal(fs.lstatSync(link).isSymbolicLink(), true);
	f.intact();
});

test("tracked changes require both --force and --yes", (t) => {
	const f = fixture(t);
	const target = f.add();
	fs.writeFileSync(path.join(target, "package.json"), "changed");
	const link = f.link(target);
	const refused = f.run(["remove", "target", "--yes"]);
	assert.equal(refused.status, 1, refused.output);
	assert.match(refused.output, /uncommitted tracked changes/);
	assert.equal(fs.lstatSync(link).isSymbolicLink(), true);
	assert.equal(f.run(["remove", "target", "--force"]).status, 0);
	assert.equal(fs.existsSync(target), true);
	const removed = f.run(["remove", "target", "--force", "--yes"]);
	assert.equal(removed.status, 0, removed.output);
	assert.equal(fs.existsSync(target), false);
	f.intact();
});

test("remove refuses reference and unregistered paths even with force and confirmation", (t) => {
	const f = fixture(t);
	const residue = path.join(f.root, "xalians-residue");
	fs.mkdirSync(residue);
	for (const target of [f.reference, residue, f.root]) {
		const result = f.run(["remove", target, "--force", "--yes"]);
		assert.equal(result.status, 1, result.output);
		assert.match(result.output, /Refusing/);
		assert.equal(fs.existsSync(target), true);
	}
	f.intact();
});

test("unknown flags fail before removal or creation can mutate anything", (t) => {
	const f = fixture(t);
	const target = f.add();
	const link = f.link(target);
	for (const args of [["remove", "target", "--dry-run", "--yes"], ["new", "unsafe", "--skip-install"]]) {
		const result = f.run(args);
		assert.equal(result.status, 1, result.output);
		assert.match(result.output, /Usage:/);
	}
	assert.equal(fs.lstatSync(link).isSymbolicLink(), true);
	assert.equal(fs.existsSync(path.join(f.root, "xalians-unsafe")), false);
	f.intact();
});

test("remove from a linked checkout resolves slug against the reference and keeps unmerged branches", (t) => {
	const f = fixture(t);
	const target = f.add();
	fs.writeFileSync(path.join(target, "new.txt"), "unmerged");
	execFileSync("git", ["-C", target, "add", "new.txt"]);
	execFileSync("git", ["-C", target, "commit", "-m", "Unmerged work"], { stdio: "pipe" });
	const runner = f.add("runner");
	const result = f.run(["remove", "target", "--yes"], { cwd: runner });
	assert.equal(result.status, 0, result.output);
	assert.match(result.output, /Kept branch "target"/);
	assert.notEqual(f.git("branch", "--list", "target"), "");
	f.intact();
});

test("remove refuses locked and currently executing worktrees", (t) => {
	const f = fixture(t);
	const target = f.add();
	const current = f.run(["remove", target, "--yes"], { cwd: target });
	assert.equal(current.status, 1, current.output);
	assert.match(current.output, /outside the target/);
	f.git("worktree", "lock", target);
	const locked = f.run(["remove", "target", "--force", "--yes"]);
	assert.equal(locked.status, 1, locked.output);
	assert.match(locked.output, /locked/);
	assert.equal(fs.existsSync(target), true);
	f.intact();
});

test("safe fallback handles Git removal failure only after links have been stripped", (t) => {
	const f = fixture(t);
	const target = f.add();
	f.link(target);
	const env = f.preload(`const cp = require('node:child_process');
const fs = require('node:fs');
const original = cp.execFileSync;
cp.execFileSync = function(command, args, options) {
  if (command === 'git' && args[0] === 'worktree' && args[1] === 'remove') {
    if (fs.existsSync(${JSON.stringify(path.join(target, "node_modules"))})) throw new Error('LINK STILL PRESENT');
    throw new Error('simulated Git failure after unlink');
  }
  return original.apply(this, arguments);
};`);
	const result = f.run(["remove", "target", "--yes"], { env });
	assert.equal(result.status, 0, result.output);
	assert.match(result.output, /simulated Git failure after unlink/);
	assert.doesNotMatch(result.output, /LINK STILL PRESENT/);
	assert.equal(fs.existsSync(target), false);
	assert.doesNotMatch(f.git("worktree", "list"), /xalians-target/);
	f.intact();
});

test("reference deletion guard preserves existing dirty state without reporting it as new damage", (t) => {
	const f = fixture(t);
	f.add();
	const missing = path.join(f.reference, "apps/web/nested/file-0.txt");
	fs.unlinkSync(missing);
	const result = f.run(["remove", "target", "--yes"]);
	assert.equal(result.status, 0, result.output);
	assert.equal(fs.existsSync(missing), false);
	fs.writeFileSync(missing, "reference file 0\n");
	f.intact();
});

for (const mode of ["remove", "prune"]) {
	test(`${mode} loudly detects new reference deletions and stops`, (t) => {
		const f = fixture(t);
		const target = mode === "remove" ? f.add() : path.join(f.root, "xalians-residue");
		if (mode === "prune") fs.mkdirSync(target);
		fs.writeFileSync(path.join(target, "trigger.txt"), "throwaway");
		const victim = path.join(f.reference, "apps/web/nested/file-0.txt");
		const env = f.preload(`const fs = require('node:fs');
const original = fs.rmdirSync;
fs.rmdirSync = function(name) {
  if (String(name).toLowerCase() === ${JSON.stringify(target)}.toLowerCase() && fs.existsSync(${JSON.stringify(victim)})) fs.unlinkSync(${JSON.stringify(victim)});
  return original.apply(this, arguments);
};
const cp = require('node:child_process');
const exec = cp.execFileSync;
cp.execFileSync = function(command, args) {
  const result = exec.apply(this, arguments);
  if (command === 'git' && args[0] === 'worktree' && args[1] === 'remove') fs.unlinkSync(${JSON.stringify(victim)});
  return result;
};`);
		const result = f.run(mode === "remove" ? ["remove", "target", "--yes"] : ["--prune", "--yes"], { env });
		assert.equal(result.status, 1, result.output);
		assert.match(result.output, /DANGER: NEWLY DELETED TRACKED FILES/);
		assert.match(result.output, /apps\/web\/nested\/file-0.txt/);
		fs.writeFileSync(victim, "reference file 0\n");
		f.intact();
	});
}

test("new runs npm ci by default from a linked checkout", (t) => {
	const f = fixture(t);
	f.remote();
	const runner = f.add("runner");
	const result = f.run(["new", "installed"], { cwd: runner });
	assert.equal(result.status, 0, result.output);
	assert.match(result.output, /Dependencies installed \(npm ci\)/);
	assert.equal(fs.existsSync(path.join(f.root, "xalians-installed/.git")), true);
	f.intact();
});

test("new --no-install skips installation, while install failure retains the registered worktree", (t) => {
	const f = fixture(t, { lock: false });
	f.remote();
	const skipped = f.run(["new", "skipped", "--no-install"]);
	assert.equal(skipped.status, 0, skipped.output);
	assert.match(skipped.output, /installation skipped/);
	const failed = f.run(["new", "failed"]);
	assert.equal(failed.status, 1, failed.output);
	assert.match(failed.output, /npm ci failed. Worktree left in place/);
	assert.equal(fs.existsSync(path.join(f.root, "xalians-failed/.git")), true);
	assert.match(f.git("worktree", "list"), /xalians-failed/);
	f.intact();
});
