/** Whole-run balance diagnostics. No production rule is changed by an experiment.
 * node apps/web/scripts/runNode.cjs packages/rules/src/dungeon/devtools/blendSimulator.ts --runs=1000 --seed=1 --out=<directory>
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { availableParallelism } from "node:os";
import { isMainThread, parentPort, Worker } from "node:worker_threads";
import {
  advanceBlend,
  BLEND_SQUAD,
  blendCommand,
  blendMoves,
  createBlendRun,
  greedyBlendPolicy,
  seatBlendEncounter,
  type BlendRun,
  type BlendConfig,
} from "../blend.ts";
import { projectBlendAct, projectBlendPass } from "../blend-preview.ts";
import {
  command,
  createRun,
  damagePreview,
  legalTargets,
  readCompanion,
  unitIds,
  type Order,
  type MoveEffect,
} from "../index.ts";
import { DISPLACE_HARM_FACTOR } from "../levers.ts";
import {
  generateXalian,
  getSpeciesTemplates,
} from "../../generator/canonicalCreatureRelease.ts";

export const POLICIES = ["random", "greedy", "preview", "lookahead"] as const;
export type Policy = (typeof POLICIES)[number];
export type Variant = string;
type RNG = () => number;
export function randomSource(seed: number): RNG {
  let value = seed >>> 0;
  return () =>
    (value = (Math.imul(value, 1664525) + 1013904223) >>> 0) / 4294967296;
}
const all = (s: Pick<BlendRun, "team" | "enemies">) => [
  ...s.team,
  ...s.enemies,
];
const identity = (s: BlendRun, order: Order | null) =>
  `${s.active!.actorId}:${order?.move ?? "pass"}`;
const same = (a: Order | null, b: Order | null) =>
  a?.move === b?.move && a?.target === b?.target;
export function choices(s: BlendRun): (Order | null)[] {
  const u = s.team.find((u) => u.id === s.active!.actorId)!;
  return [
    ...blendMoves(s).flatMap((move) =>
      legalTargets(s, u, move).map((t) => ({ move, target: t.id }))
    ),
    null,
  ];
}
/** Health-equivalent utility, deliberately public and independent of the live RNG.
 * A fallen ally loses future actions; enemy defeats remove future incoming actions.
 * Status prices are heuristic. Exact preview branches are facts, these prices are not.
 */
export function positionValue(s: BlendRun): number {
  if (s.phase === "won") return 10000;
  if (s.phase === "lost" || s.phase === "retreated") return -10000;
  let value = s.room * 300 + (s.phase === "camp" ? 300 : 0);
  for (const u of all(s)) {
    const sign = u.enemy ? -1 : 1;
    value += sign * (u.hp + (u.hp > 0 ? 35 : 0));
    if (u.hp <= 0) continue;
    for (const c of u.conditions) {
      const price =
        c.status === "stunned"
          ? -12
          : c.status === "slowed"
          ? -6
          : c.status === "frightened"
          ? -6
          : c.group === "degrading"
          ? -4
          : c.group === "guarding" || c.group === "mending"
          ? 4
          : c.group === "binding" || c.group === "attention"
          ? -5
          : 0;
      value += sign * price * (c.sustained ? 2 : Math.min(2, c.remaining));
    }
    if (u.ward) value += sign * 5;
    if (u.charge !== null) value += sign * 8;
  }
  return value;
}
export type Ranked = { order: Order | null; value: number; incomplete: number };
export function previewRanking(s: BlendRun): Ranked[] {
  return choices(s)
    .map((order) => {
      const p = order ? projectBlendAct(s, order) : projectBlendPass(s);
      const value = p.branches.reduce((sum, b) => {
        let score = positionValue(b.state);
        // A charge start has no current damage. Price its explicitly conditional release
        // at half weight, never pretend that it has already dealt that damage.
        if (b.release?.aims.length)
          score +=
            0.5 *
            Math.max(
              ...b.release.aims.map((aim) =>
                aim.branches.reduce(
                  (n, r) =>
                    n +
                    r.probability *
                      (positionValue(r.state) - positionValue(b.state)),
                  0
                )
              )
            );
        return sum + b.probability * score;
      }, 0);
      return {
        order,
        value,
        incomplete: p.branches.reduce(
          (n, b) => n + (b.complete ? 0 : b.probability),
          0
        ),
      };
    })
    .sort((a, b) => b.value - a.value);
}
function compact(s: BlendRun): BlendRun {
  // Histories are observation only. Bound clone cost without changing live mechanics.
  s.log = [];
  s.trace = [];
  return s;
}
export function camp(s: BlendRun, variant = "baseline"): BlendRun {
  const fallen = s.team.find((u) => u.hp <= 0);
  if (fallen && s.revival)
    s = blendCommand(s, { kind: "revive", id: fallen.id }).state;
  if (variant === "baseline")
    return blendCommand(s, { kind: "continue" }).state;
  const next = seatBlendEncounter(
    experiment(command(s, { kind: "advance" }), variant, false)
  );
  next.stats = s.stats;
  next.stats.encounters.push({ room: next.room, opportunities: {} });
  next.nextOpportunity = s.nextOpportunity;
  return advanceBlend(next).state;
}
export function createExperimentRun(seed: number, variant: Variant): BlendRun {
  if (variant === "baseline") return createBlendRun(seed);
  const battle = createRun(seed),
    templates = getSpeciesTemplates(),
    ids = unitIds(BLEND_SQUAD.map(([species]) => species));
  battle.team = BLEND_SQUAD.map(([species, ordinal], i) =>
    readCompanion(
      generateXalian(species, `blend-pass1-${species}-${ordinal}`, {
        serial: 1,
        origin: templates.find((t) => t.key === species)!.homePlanet,
        profile: "full",
        generatedAt: "2026-12-01T00:00:00.000Z",
      }),
      ids[i],
      undefined,
      { blendTempo: true }
    )
  );
  battle.phase = "camp";
  battle.room = -1;
  battle.rng = seed >>> 0;
  const seated = seatBlendEncounter(
    experiment(command(battle, { kind: "advance" }), variant, true)
  );
  return advanceBlend(seated).state;
}
function step(s: BlendRun, order: Order | null): BlendRun {
  return blendCommand(s, {
    kind: "act",
    opportunity: s.active!.opportunity,
    order,
  }).state;
}
/** Beam of the three best exact-preview cells, two independent three-decision
 * rollouts each, followed by the same position evaluator. Never reads the live dice.
 * The shortlist is an explicit limitation: this is a reference bot, not optimal play.
 */
export function lookaheadRanking(
  s: BlendRun,
  ranked = previewRanking(s),
  variant = "baseline"
): Ranked[] {
  const candidates = ranked
    .filter(
      (x, i) => ranked.findIndex((y) => y.order?.move === x.order?.move) === i
    )
    .slice(0, 3);
  return candidates
    .map((candidate) => rolloutValue(s, candidate, variant))
    .sort((a, b) => b.value - a.value);
}
function rolloutValue(
  s: BlendRun,
  candidate: Ranked,
  variant = "baseline"
): Ranked {
  let total = 0;
  for (let sample = 0; sample < 2; sample++) {
    let future = structuredClone(s);
    future.rng =
      (s.seed ^
        Math.imul(s.nextOpportunity, 2654435761) ^
        Math.imul(sample + 1, 2246822519)) >>>
      0;
    future = compact(step(future, candidate.order));
    for (
      let depth = 0;
      depth < 3 && (future.phase === "planning" || future.phase === "camp");
      depth++
    )
      future =
        future.phase === "camp"
          ? compact(camp(future, variant))
          : compact(step(future, greedyBlendPolicy(future)));
    total += positionValue(future) / 2;
  }
  return { ...candidate, value: total };
}
const suppressed = (e: Pick<MoveEffect, "status" | "type">, variant: Variant) =>
  (variant === "no-control" &&
    (["frightened", "slowed", "stunned"].includes(e.status ?? "") ||
      e.type === "displace")) ||
  (variant === "no-fear" && e.status === "frightened") ||
  (variant === "no-slow" && e.status === "slowed") ||
  (variant === "no-stun" && e.status === "stunned") ||
  (variant === "no-displace" && e.type === "displace");
/** Mutate only a newly created local fixture, once per sector. Unsupported effects
 * retain their keys so dependent effects remain admitted and correctly fail.
 */
export function experiment<T extends Pick<BlendRun, "team" | "enemies">>(
  s: T,
  variant: Variant,
  includeTeam = true
): T {
  if (variant === "baseline") return s;
  const buff = /^buff-([a-z]+)-(\d)$/.exec(variant);
  for (const u of includeTeam ? all(s) : s.enemies) {
    if (variant === "tough-enemies" && u.enemy) {
      u.max *= 1.25;
      u.hp *= 1.25;
    }
    for (const [i, m] of [...u.moves, ...u.passives].entries()) {
      for (const e of m.effects) {
        if (
          variant === "short-slow" &&
          u.species === "hippochamp" &&
          i === 2 &&
          e.status === "slowed"
        )
          e.opportunities = 1;
        if (
          variant === "reliable-bind" &&
          u.species === "voltish" &&
          i === 1 &&
          e.support === "bind"
        )
          e.likelihood = "likely";
        if (variant === "impact-only-pulls" && e.support === "displace") {
          (
            e as MoveEffect & { originalDisplaceIntensity: number }
          ).originalDisplaceIntensity = e.intensity;
          e.intensity *= DISPLACE_HARM_FACTOR;
          e.support = "harm";
          e.type = "harm";
        }
        if (suppressed(e, variant)) {
          e.support = "unsupported";
          e.reason = "Simulator control ablation.";
        }
        if (
          buff &&
          u.species === buff[1] &&
          i === Number(buff[2]) &&
          e.support === "harm"
        )
          e.intensity *= 1.25;
      }
      if (variant === "repeatable" && "recovery" in m)
        m.recovery = "repeatable";
      if (variant === "no-signature-cost") m.signature = false;
    }
    u.conditions = u.conditions.filter(
      (c) => !suppressed({ status: c.status, type: "status" }, variant)
    );
    for (const p of u.passives)
      p.conditions = p.conditions.filter(
        (c) => !suppressed({ status: c.status, type: "status" }, variant)
      );
  }
  return s;
}
export type MoveCounts = {
  available: number;
  measuredAvailable: number;
  chosen: number;
  best: number;
  competitive: number;
  name: string;
};
export type RunMeasurement = {
  seed: number;
  policy: Policy;
  variant: Variant;
  end: string;
  room: number;
  decisions: number;
  opportunities: number;
  clock: number;
  minutes: number;
  hp: number;
  moves: Record<string, MoveCounts>;
  gaps: number[];
  moveGaps: number[];
  gapByRoom: number[][];
  closeOptions: number[];
  regret: number[];
  incomplete: number;
  controls: Record<string, number>;
  chargesBroken: number;
  harmMismatches: number;
  lastDecision?: { room: number; time: number; living: number; hp: number };
  certificate?: {
    result: "win-reachable" | "seed-locked-loss" | "unknown";
    nodes: number;
    room: number;
    decision: number;
  };
};
/** Exhaust all legal actions, targets and Pass for a fixed future seed, including
 * camp revival choices. Budget/depth exhaustion returns unknown, never a loss proof.
 * This does not prove loss across every possible future random sequence.
 */
export function certifySeededLoss(start: BlendRun, budget = 500, depth = 12) {
  let nodes = 0;
  function visit(
    s: BlendRun,
    remaining: number
  ): "win-reachable" | "seed-locked-loss" | "unknown" {
    if (s.phase === "won") return "win-reachable";
    if (s.phase === "lost" || s.phase === "retreated")
      return "seed-locked-loss";
    if (++nodes > budget || !remaining) return "unknown";
    let unknown = false;
    if (s.phase === "camp") {
      const alternatives = [
        compact(blendCommand(s, { kind: "continue" }).state),
      ];
      if (s.revival)
        for (const u of s.team.filter((u) => u.hp <= 0))
          alternatives.push(
            compact(
              blendCommand(
                blendCommand(s, { kind: "revive", id: u.id }).state,
                { kind: "continue" }
              ).state
            )
          );
      for (const state of alternatives) {
        const result = visit(state, remaining - 1);
        if (result === "win-reachable") return result;
        unknown ||= result === "unknown";
      }
    } else
      for (const order of choices(s)) {
        const result = visit(compact(step(s, order)), remaining - 1);
        if (result === "win-reachable") return result;
        unknown ||= result === "unknown";
        if (nodes > budget) break;
      }
    return unknown ? "unknown" : "seed-locked-loss";
  }
  return { result: visit(start, depth), nodes };
}
export function simulateRun(
  seed: number,
  policy: Policy,
  variant: Variant = "baseline",
  diagnostics = true,
  config: BlendConfig = {}
): RunMeasurement {
  let s = variant === "baseline" ? createBlendRun(seed, config) : createExperimentRun(seed, variant),
    clock = 0;
  const draw = randomSource(seed ^ 0xa5a5f00d);
  const r: RunMeasurement = {
    seed,
    policy,
    variant,
    end: "",
    room: 1,
    decisions: 0,
    opportunities: 0,
    clock: 0,
    minutes: 0,
    hp: 0,
    moves: {},
    gaps: [],
    moveGaps: [],
    gapByRoom: [[], [], [], []],
    closeOptions: [],
    regret: [],
    incomplete: 0,
    controls: {},
    chargesBroken: 0,
    harmMismatches: 0,
  };
  for (const u of s.team)
    for (const [i, m] of u.moves.entries())
      r.moves[`${u.id}:${i}`] = {
        available: 0,
        measuredAvailable: 0,
        chosen: 0,
        best: 0,
        competitive: 0,
        name: m.name,
      };
  const tail: { state: BlendRun; decision: number }[] = [];
  const observe = (state: BlendRun) => {
    for (const e of state.trace) {
      const tag =
        e.status ?? (e.kind === "displace" ? "pull-charge-break" : "");
      if (
        ["frightened", "slowed", "stunned", "pull-charge-break"].includes(
          tag
        ) &&
        ["status", "lost", "displace"].includes(e.kind)
      )
        r.controls[tag] = (r.controls[tag] ?? 0) + 1;
    }
    compact(state);
  };
  observe(s);
  while (s.phase === "planning" || s.phase === "camp") {
    if (s.phase === "camp") {
      clock += s.time;
      s = camp(s, variant);
      observe(s);
      continue;
    }
    r.decisions++;
    if (r.decisions > 3000)
      throw new Error(
        `Safety limit: seed ${seed} ${policy}; no partial run is accepted.`
      );
    const orders = choices(s),
      keys = new Set(orders.map((o) => identity(s, o)));
    if (variant === "impact-only-pulls")
      for (const u of all(s))
        for (const m of u.moves) {
          const original = structuredClone(m);
          for (const e of original.effects) {
            const intensity = (
              e as MoveEffect & { originalDisplaceIntensity?: number }
            ).originalDisplaceIntensity;
            if (intensity !== undefined) {
              e.intensity = intensity;
              e.support = "displace";
              e.type = "displace";
            }
          }
          for (const t of all(s).filter((t) => t.hp > 0 && t.enemy !== u.enemy))
            if (damagePreview(u, m, t) !== damagePreview(u, original, t))
              r.harmMismatches++;
        }
    for (const key of keys) if (r.moves[key]) r.moves[key].available++;
    const measure =
      diagnostics &&
      (policy === "preview" || policy === "lookahead" || r.decisions % 8 === 1);
    const ranked =
      measure || policy === "preview" || policy === "lookahead"
        ? previewRanking(s)
        : undefined;
    const ahead =
      policy === "lookahead" || measure
        ? lookaheadRanking(s, ranked, variant)
        : undefined;
    const order =
      policy === "random"
        ? orders[Math.floor(draw() * orders.length)]
        : policy === "greedy"
        ? greedyBlendPolicy(s)
        : policy === "preview"
        ? ranked![0].order
        : ahead![0].order;
    const key = identity(s, order);
    if (r.moves[key]) r.moves[key].chosen++;
    if (measure && ranked) {
      const gap = ranked.length > 1 ? ranked[0].value - ranked[1].value : 0;
      r.gaps.push(gap);
      r.gapByRoom[s.room].push(gap);
      const distinct = ranked.filter(
        (x, i) => ranked.findIndex((y) => y.order?.move === x.order?.move) === i
      );
      r.moveGaps.push(
        distinct.length > 1 ? distinct[0].value - distinct[1].value : 0
      );
      for (const k of keys) if (r.moves[k]) r.moves[k].measuredAvailable++;
      r.closeOptions.push(
        ranked.filter((x) => ranked[0].value - x.value <= 5).length
      );
      r.incomplete += ranked.reduce(
        (n, x) => n + (x.incomplete > 0 ? 1 : 0),
        0
      );
      for (const k of new Set(
        ranked
          .filter((x) => Math.abs(ranked[0].value - x.value) < 1e-8)
          .map((x) => identity(s, x.order))
      ))
        if (r.moves[k]) r.moves[k].best++;
      for (const k of new Set(
        ranked
          .filter((x) => ranked[0].value - x.value <= 5)
          .map((x) => identity(s, x.order))
      ))
        if (r.moves[k]) r.moves[k].competitive++;
      const chosen =
        ahead!.find((x) => same(x.order, order)) ??
        rolloutValue(s, ranked.find((x) => same(x.order, order))!, variant);
      // Signed regret can be negative: the shallow reference can miss a good action.
      r.regret.push(ahead![0].value - chosen.value);
    }
    if (diagnostics) {
      tail.push({ state: structuredClone(s), decision: r.decisions });
      if (tail.length > 4) tail.shift();
    }
    const next = step(s, order);
    observe(next);
    s = next;
  }
  r.end = s.phase;
  r.room = s.room + 1;
  r.clock = clock + s.time;
  r.opportunities = Object.values(s.stats.opportunities).reduce(
    (a, b) => a + b,
    0
  );
  r.minutes = (r.decisions * 10) / 60; // Explicit pacing assumption, not observed human time.
  r.hp = s.team.reduce((n, u) => n + u.hp, 0);
  r.chargesBroken = s.stats.charges.broken;
  const last = tail.at(-1)?.state;
  if (last && s.phase !== "won") {
    r.lastDecision = {
      room: last.room + 1,
      time: last.time,
      living: last.team.filter((u) => u.hp > 0).length,
      hp: last.team.reduce((n, u) => n + u.hp, 0),
    };
    // Search the final four decisions on every sixteenth seed. This bounds cost and
    // makes the limited coverage explicit instead of claiming an earliest global lock.
    if (variant === "baseline" && seed % 16 === 0)
      for (const entry of tail) {
        const certificate = certifySeededLoss(entry.state);
        r.certificate = {
          ...certificate,
          room: entry.state.room + 1,
          decision: entry.decision,
        };
        if (certificate.result === "seed-locked-loss") break;
      }
  }
  return r;
}
export function interval(n: number, total: number): [number, number] {
  if (!total) return [0, 1];
  const z = 1.96,
    p = n / total,
    d = 1 + (z * z) / total;
  const center = (p + (z * z) / (2 * total)) / d,
    half =
      (z * Math.sqrt((p * (1 - p)) / total + (z * z) / (4 * total * total))) /
      d;
  return [center - half, center + half];
}
export function summarize(runs: RunMeasurement[]) {
  const mean = (values: number[]) =>
    values.reduce((a, b) => a + b, 0) / (values.length || 1);
  const gaps = runs.flatMap((r) => r.gaps),
    wins = runs.filter((r) => r.end === "won").length;
  const moves: Record<string, MoveCounts> = {};
  for (const r of runs)
    for (const [key, v] of Object.entries(r.moves)) {
      const m = (moves[key] ??= {
        name: v.name,
        available: 0,
        measuredAvailable: 0,
        chosen: 0,
        best: 0,
        competitive: 0,
      });
      for (const k of [
        "available",
        "measuredAvailable",
        "chosen",
        "best",
        "competitive",
      ] as const)
        m[k] += v[k];
    }
  return {
    count: runs.length,
    wins,
    winRate: wins / (runs.length || 1),
    winCI: interval(wins, runs.length),
    sectors: [1, 2, 3, 4].map(
      (room) => runs.filter((r) => r.room >= room).length
    ),
    meanSector: mean(runs.map((r) => r.room)),
    decisions: mean(runs.map((r) => r.decisions)),
    opportunities: mean(runs.map((r) => r.opportunities)),
    minutes: mean(runs.map((r) => r.minutes)),
    clock: mean(runs.map((r) => r.clock)),
    moves,
    decisionsMeasured: gaps.length,
    gapMean: mean(gaps),
    gapZero: gaps.filter((v) => v < 1e-8).length,
    gapClose: gaps.filter((v) => v <= 5).length,
    gapObvious: gaps.filter((v) => v > 20).length,
    moveGapMean: mean(runs.flatMap((r) => r.moveGaps)),
    moveGapClose: runs.flatMap((r) => r.moveGaps).filter((v) => v <= 5).length,
    closeOptions: mean(runs.flatMap((r) => r.closeOptions)),
    bySector: [0, 1, 2, 3].map((i) => {
      const g = runs.flatMap((r) => r.gapByRoom[i]);
      return {
        count: g.length,
        mean: mean(g),
        close: g.filter((v) => v <= 5).length,
      };
    }),
    regretMean: mean(runs.flatMap((r) => r.regret)),
    regretCount: runs.reduce((n, r) => n + r.regret.length, 0),
    incomplete: runs.reduce((n, r) => n + r.incomplete, 0),
    controlRuns: Object.fromEntries(
      ["frightened", "slowed", "stunned", "pull-charge-break"].map((tag) => [
        tag,
        runs.filter((r) => r.controls[tag]).length,
      ])
    ),
    harmMismatches: runs.reduce((n, r) => n + r.harmMismatches, 0),
    brokenChargeRuns: runs.filter((r) => r.chargesBroken > 0).length,
    certificates: Object.fromEntries(
      ["seed-locked-loss", "win-reachable", "unknown"].map((tag) => [
        tag,
        runs.filter((r) => r.certificate?.result === tag).length,
      ])
    ),
  };
}
type Job = {
  seed: number;
  policy: Policy;
  variant: Variant;
  diagnostics: boolean;
};
async function main() {
  const arg = (name: string, fallback: string) =>
    process.argv
      .find((a) => a.startsWith(`--${name}=`))
      ?.slice(name.length + 3) ?? fallback;
  const count = Number(arg("runs", "1000")),
    seed = Number(arg("seed", "1"));
  const workers = Number(
    arg(
      "workers",
      String(Math.min(12, Math.max(1, availableParallelism() - 4)))
    )
  );
  const seconds = Number(arg("seconds", "1200"));
  const policies = arg("policies", POLICIES.join(",")).split(",") as Policy[];
  const variants = arg("variants", "baseline").split(",");
  const knownVariants = [
    "baseline",
    "no-control",
    "no-fear",
    "no-slow",
    "no-stun",
    "no-displace",
    "impact-only-pulls",
    "repeatable",
    "no-signature-cost",
    "reliable-bind",
    "short-slow",
    "tough-enemies",
  ];
  if (
    variants.some(
      (v) =>
        !knownVariants.includes(v) &&
        !/^buff-(bioflim|hippochamp|vespersyn|voltish)-[0-3]$/.test(v)
    )
  )
    throw new Error("Unknown experiment variant.");
  if (
    ![count, workers].every((n) => Number.isInteger(n) && n > 0) ||
    !Number.isInteger(seed) ||
    !(seconds > 0) ||
    policies.some((p) => !POLICIES.includes(p))
  )
    throw new Error("Invalid simulator arguments.");
  const jobs: Job[] = [];
  for (let i = 0; i < count; i++)
    for (const variant of variants)
      for (const policy of policies)
        jobs.push({
          seed: seed + i,
          policy,
          variant,
          diagnostics: arg("diagnostics", "true") !== "false",
        });
  const source = readFileSync(__filename, "utf8"),
    start = Date.now(),
    results: RunMeasurement[] = [];
  await Promise.all(
    Array.from({ length: Math.min(workers, jobs.length) }, async () => {
      const worker = new Worker(source, { eval: true });
      try {
        while (jobs.length && Date.now() - start < seconds * 1000) {
          const job = jobs.shift()!;
          const value = await new Promise<RunMeasurement>((resolve, reject) => {
            const fail = (e: Error) => {
              worker.off("message", done);
              reject(e);
            };
            const done = (v: RunMeasurement) => {
              worker.off("error", fail);
              resolve(v);
            };
            worker.once("error", fail);
            worker.once("message", done);
            worker.postMessage(job);
          });
          results.push(value);
          if (results.length % 20 === 0)
            process.stdout.write(
              `${results.length}/${
                count * policies.length * variants.length
              } complete (${((Date.now() - start) / 1000).toFixed(1)}s)\n`
            );
        }
      } finally {
        await worker.terminate();
      }
    })
  );
  results.sort(
    (a, b) =>
      a.seed - b.seed ||
      a.variant.localeCompare(b.variant) ||
      a.policy.localeCompare(b.policy)
  );
  const summaries = Object.fromEntries(
    variants.flatMap((v) =>
      policies.map((p) => [
        `${v}/${p}`,
        summarize(results.filter((r) => r.variant === v && r.policy === p)),
      ])
    )
  );
  const report = {
    workers,
    dispatchBudgetSeconds: seconds,
    diagnostics: arg("diagnostics", "true") !== "false",
    seed,
    requested: count,
    seconds: (Date.now() - start) / 1000,
    variants,
    policies,
    summaries,
    runs: results,
  };
  const out = arg("out", "");
  if (out) {
    mkdirSync(out, { recursive: true });
    writeFileSync(
      join(out, "results.json"),
      JSON.stringify(report, null, 2) + "\n"
    );
  }
  console.log(JSON.stringify({ seconds: report.seconds, summaries }, null, 2));
}
if (!isMainThread)
  parentPort!.on("message", (job: Job) =>
    parentPort!.postMessage(
      simulateRun(job.seed, job.policy, job.variant, job.diagnostics)
    )
  );
else if (process.argv[1]?.replaceAll("\\", "/").endsWith("/blendSimulator.ts"))
  void main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
  });
