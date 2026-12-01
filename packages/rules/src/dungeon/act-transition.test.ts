import { describe, expect, it } from "vitest";
import {
  cleanupSustained, command, damagePreview, resolveAct,
  type ActOptions, type Passive, type Run, type Unit,
} from "./index.ts";
import { condition, harm, move, status, table } from "./fixtures/act-cases.ts";

const get = (s: Run, id: string) => [...s.team, ...s.enemies].find((u) => u.id === id)!;
const act = (s: Run, u: Unit, target: Unit, options: ActOptions = {}, index = 0) =>
  resolveAct(s, u.id, { move: index, target: target.id }, options);
const reply = (over: Partial<Passive> = {}): Passive => ({
  key: "reply", name: "Reply", signature: false, kind: "triggered", trigger: "harmed",
  effects: [harm()], cooldown: 0, conditions: [], support: "supported", ...over,
});
const addReply = (u: Unit, passive = reply()) => {
  u.passives.push(passive);
  u.passiveCooldowns.push(0);
};
const events = (r: ReturnType<typeof resolveAct>, kind: string) =>
  r.frames.filter((f) => f.event?.kind === kind).map((f) => f.event!);

describe("single-act seam", () => {
  it("keeps every correction off by default and accepts explicit false options", () => {
    const { state, actor, foe } = table();
    actor.conditions = [condition("frightened", "attention")];
    expect(act(state, actor, foe, {
      expiryAtClose: false, liveSourceSustain: false, passiveSignatures: false, canceledRelease: false,
    })).toEqual(act(state, actor, foe));
  });
  it("opens only the named actor, finishes replies and leaves round bookkeeping to the caller", () => {
    const { state, actor, foe } = table();
    actor.ward = foe.ward = true;
    actor.cooldowns = [2];
    foe.cooldowns = [2];
    foe.passiveCooldowns = [1];
    actor.conditions = [condition("burning", "degrading", { element: "fire", remaining: 2 })];
    const before = structuredClone(state);
    const r = act(state, actor, foe);
    expect(state).toEqual(before);
    expect(get(r.state, actor.id).ward).toBe(false);
    expect(get(r.state, foe.id).ward).toBe(true);
    expect(get(r.state, foe.id).cooldowns).toEqual([2]);
    expect(get(r.state, foe.id).passiveCooldowns).toEqual([1]);
    expect(r.state.round).toBe(state.round);
    expect(r.state.orders).toEqual(state.orders);
    expect(r.state.phase).toBe(state.phase);
    expect(r.state.stalled).toBe(state.stalled);
    expect(events(r, "round")).toHaveLength(0);
    expect(events(r, "tick")).toHaveLength(1);
  });
  it("does not tick a fallen actor or evaluate final defeat before the wrapper", () => {
    const { state, actor, foe } = table();
    actor.hp = 0;
    expect(act(state, actor, foe).frames).toEqual([]);
    actor.hp = 500;
    foe.hp = 1;
    const r = act(state, actor, foe);
    expect(get(r.state, foe.id).hp).toBe(0);
    expect(r.state.phase).toBe("planning");
    expect(r.state.xp).toBe(0);
  });
  it("finishes a lethal reply before returning", () => {
    const { state, actor, foe } = table();
    actor.hp = 1;
    addReply(foe);
    const r = act(state, actor, foe);
    expect(events(r, "react")).toHaveLength(1);
    expect(get(r.state, actor.id).hp).toBe(0);
    expect(r.state.phase).toBe("planning");
  });
});

describe("C01-expiry-at-close", () => {
  const options = { expiryAtClose: true };
  it.each(["frightened", "blinded"])("keeps last-opportunity %s on the hit, then expires it", (name) => {
    const { state, actor, foe } = table();
    actor.conditions = [condition(name, name === "blinded" ? "senses" : "attention")];
    const preview = damagePreview(actor, actor.moves[0], foe);
    const corrected = act(state, actor, foe, options);
    const classic = act(state, actor, foe);
    expect(events(corrected, "hit")[0].amount).toBe(preview);
    expect(events(classic, "hit")[0].amount).toBeGreaterThan(preview);
    expect(get(corrected.state, actor.id).conditions).toEqual([]);
    expect(corrected.frames.at(-1)?.event?.kind).toBe("expired");
  });
  it("keeps sedation through the actor's opportunity and its reply layer", () => {
    const { state, actor, foe } = table();
    // An opponent's reply can harm an ally and provoke no nested response. The actor's
    // sedation must remain observable throughout that synchronous reply transaction.
    actor.conditions = [condition("sedated", "tempo")];
    addReply(foe);
    const r = act(state, actor, foe, options);
    const duringReply = r.frames.find((f) => f.event?.kind === "react")!;
    expect(duringReply.team[0].conditions.some((c) => c.status === "sedated")).toBe(true);
    expect(get(r.state, actor.id).conditions).toEqual([]);
  });
  it.each(["mending", "shielded"])("retains a new self %s for its full duration without an immediate tick", (name) => {
    const { state, actor, foe } = table();
    actor.hp -= 20;
    actor.moves = [move([status(name, name === "mending" ? "mending" : "guarding", { recipient: "self", opportunities: 2 })])];
    const r = act(state, actor, foe, options);
    expect(get(r.state, actor.id).conditions[0].remaining).toBe(2);
    expect(events(r, "tick")).toHaveLength(0);
  });
  it.each([[1, 2, 2], [5, 2, 4], [1, 1, 1]])("refresh %i with %i leaves %i", (old, fresh, expected) => {
    const { state, actor, foe } = table();
    actor.conditions = [condition("mending", "mending", { remaining: old })];
    actor.moves = [move([status("mending", "mending", { recipient: "self", opportunities: fresh })])];
    const r = act(state, actor, foe, options);
    expect(get(r.state, actor.id).conditions[0].remaining).toBe(expected);
  });
  it.each([false, true])("cleanse does not resurrect an old snapshot; reapply=%s", (reapply) => {
    const { state, actor, foe } = table();
    actor.conditions = [condition("mending", "mending", { remaining: 5 })];
    actor.moves = [move([
      { key: "clear", type: "remove", support: "remove", recipient: "self", likelihood: "consistent", intensity: 0, methods: ["cleansing"] },
      ...(reapply ? [status("mending", "mending", { recipient: "self", opportunities: 2 })] : []),
    ])];
    const r = act(state, actor, foe, options);
    expect(get(r.state, actor.id).conditions.map((c) => c.remaining)).toEqual(reapply ? [2] : []);
  });
  it.each(["restrained", "stunned"])("reaction %s retains its duration and denies exactly the next opportunity", (name) => {
    const { state, actor, foe } = table();
    actor.moves = [move([harm()], { approach: "closing" })];
    addReply(foe, reply({ effects: [status(name, name === "stunned" ? "shock" : "binding")] }));
    const first = act(state, actor, foe, options);
    const changed = get(first.state, actor.id);
    expect(changed.conditions[0].remaining).toBe(1);
    if (name === "stunned") expect(changed.sinceStunned).toBe(0);
    const second = act(first.state, actor, foe, options);
    expect(events(second, name === "stunned" ? "lost" : "blocked")).toHaveLength(1);
    expect(get(second.state, actor.id).conditions).toEqual([]);
    expect(events(second, "hit")).toHaveLength(0);
  });
  it("preserves permanent conditions and expires old control on skipped opportunities", () => {
    const { state, actor, foe } = table();
    actor.conditions = [condition("entranced", "attention"), condition("mending", "mending", { remaining: Infinity })];
    const r = act(state, actor, foe, options);
    expect(events(r, "lost")).toHaveLength(1);
    expect(get(r.state, actor.id).conditions.map((c) => c.remaining)).toEqual([Infinity]);
  });
  it("advances the recent-control window before a new reaction resets it", () => {
    const { state, actor, foe } = table();
    actor.sinceStunned = 1;
    addReply(foe, reply({ effects: [status("stunned", "shock")] }));
    const r = act(state, actor, foe, options);
    expect(events(r, "status")).toHaveLength(1);
    expect(get(r.state, actor.id).sinceStunned).toBe(0);
  });
  it("does not enable C03 when only close-time expiry is requested", () => {
    const { state, actor, foe } = table();
    actor.conditions = [condition("mending", "mending", { source: foe.id, sustained: true })];
    expect(get(act(state, actor, foe, options).state, actor.id).conditions).toEqual([]);
  });
});

describe("C03-live-source", () => {
  it.each([false, true])("sustains over several own acts, with expiryAtClose=%s", (expiryAtClose) => {
    const { state, actor, foe } = table();
    actor.conditions = [condition("mending", "mending", { source: foe.id, sustained: true })];
    let s = state;
    for (let i = 0; i < 4; i++) s = act(s, actor, foe, { liveSourceSustain: true, expiryAtClose }).state;
    expect(get(s, actor.id).conditions[0].remaining).toBe(1);
    expect(get(act(state, actor, foe).state, actor.id).conditions).toEqual([]);
  });
  it("cleans absent/dead source before degrading ticks, retaining permanent states", () => {
    const { state, actor, foe } = table();
    actor.conditions = [
      condition("burning", "degrading", { source: "absent", element: "fire", sustained: true }),
      condition("mending", "mending", { source: "innate", remaining: Infinity, sustained: true }),
    ];
    const r = act(state, actor, foe, { liveSourceSustain: true });
    expect(events(r, "tick")).toHaveLength(0);
    expect(get(r.state, actor.id).hp).toBe(actor.hp);
    expect(get(r.state, actor.id).conditions[0].remaining).toBe(Infinity);
  });
  it("removes source-bound sedation after harm and before replies", () => {
    const { state, actor, foe } = table();
    const source = structuredClone(foe);
    source.id = "source";
    source.hp = 1;
    source.passives = [];
    state.enemies.push(source);
    foe.conditions = [condition("sedated", "tempo", { source: source.id, sustained: true })];
    addReply(foe);
    actor.moves = [move([harm({ recipient: "area" })], { area: { shape: "sweep", extent: "large", anchor: "target" } })];
    const r = act(state, actor, foe, { liveSourceSustain: true });
    expect(get(r.state, source.id).hp).toBe(0);
    expect(events(r, "react")).toHaveLength(1);
    expect(r.frames.findIndex((f) => f.event?.kind === "expired")).toBeLessThan(r.frames.findIndex((f) => f.event?.kind === "react"));
  });
  it("cleans conditions on every victim immediately after the source falls to a reply", () => {
    const { state, actor, foe } = table();
    actor.hp = 1;
    foe.conditions = [condition("mending", "mending", { source: actor.id, sustained: true })];
    addReply(foe);
    const r = act(state, actor, foe, { liveSourceSustain: true });
    expect(get(r.state, actor.id).hp).toBe(0);
    expect(get(r.state, foe.id).conditions).toEqual([]);
  });
  it.each([false, true])("uses one finite opportunity when an application starts with an absent source; refresh=%s", (refresh) => {
    const { state, actor, foe } = table();
    actor.hp = 1;
    if (refresh) foe.conditions = [condition("frightened", "attention", { source: foe.id, sustained: true })];
    // Fitted fallback exercises an effect applied after its actor falls to recoil.
    actor.moves = [move([harm(), status("frightened", "attention", { sustained: true })], { fallback: true })];
    const r = act(state, actor, foe, { liveSourceSustain: true });
    expect(get(r.state, actor.id).hp).toBe(0);
    const c = get(r.state, foe.id).conditions[0];
    expect(c.remaining).toBe(1);
    expect(c.sustained).toBe(true);
    expect(c.sustainedFallback).toBe(true);
    const next = act(r.state, foe, actor, { liveSourceSustain: true });
    expect(get(next.state, foe.id).conditions).toEqual([]);
  });
  it("offers the same idempotent cleanup for a copied state before future projection reads", () => {
    const { state, actor } = table();
    actor.conditions = [condition("restrained", "binding", { source: "absent", sustained: true })];
    actor.bound = 1;
    const copy = structuredClone(state);
    cleanupSustained(copy);
    cleanupSustained(copy);
    expect(get(copy, actor.id).conditions).toEqual([]);
    expect(get(copy, actor.id).bound).toBe(0);
    expect(actor.conditions).toHaveLength(1);
  });
  it.each([5, Infinity])("absent-source refresh retains old duration %s under C04", (remaining) => {
    const { state, actor, foe } = table();
    actor.hp = 1;
    foe.conditions = [condition("frightened", "attention", { source: foe.id, sustained: true, remaining })];
    actor.moves = [move([harm(), status("frightened", "attention", { sustained: true })], { fallback: true })];
    const refreshed = act(state, actor, foe, { liveSourceSustain: true, expiryAtClose: true });
    expect(get(refreshed.state, foe.id).conditions[0].remaining).toBe(remaining);
    const consumed = act(refreshed.state, foe, actor, { liveSourceSustain: true, expiryAtClose: true });
    expect(get(consumed.state, foe.id).conditions[0].remaining).toBe(remaining === Infinity ? Infinity : remaining - 1);
  });
});

describe("C07-passive-signature", () => {
  it.each(["consistent", "occasional"] as const)("spends on first firing including a failed %s status roll", (likelihood) => {
    const { state, actor, foe } = table();
    state.rng = 100000; // Next LCG draw exceeds the occasional threshold.
    addReply(foe, reply({ signature: true, effects: [status("frightened", "attention", { likelihood })] }));
    const first = act(state, actor, foe, { passiveSignatures: true });
    expect(events(first, "react")).toHaveLength(1);
    expect(events(first, likelihood === "consistent" ? "status" : "resisted")).toHaveLength(1);
    const owner = get(first.state, foe.id);
    expect(owner.passiveSignatureSpent).toEqual([true]);
    expect(owner.signatureSpent).toBe(false);
    owner.passiveCooldowns = [0];
    expect(events(act(first.state, actor, foe, { passiveSignatures: true }), "react")).toHaveLength(0);
    expect(events(act(first.state, actor, foe), "react")).toHaveLength(1);
  });
  it("lets a nonsignature reply fire alongside a spent signature on later triggers", () => {
    const { state, actor, foe } = table();
    addReply(foe, reply({ signature: true }));
    addReply(foe, reply({ key: "ordinary", name: "Ordinary" }));
    const first = act(state, actor, foe, { passiveSignatures: true });
    expect(events(first, "react")[0].moveName).toBe("Reply");
    const second = act(first.state, actor, foe, { passiveSignatures: true });
    expect(events(second, "react").map((e) => e.moveName)).toEqual(["Ordinary"]);
  });
  it("spends nothing for unsupported/untriggered/ongoing signatures and resets at encounter entry", () => {
    const { state, actor, foe } = table();
    addReply(foe, reply({ signature: true, support: "unsupported" }));
    addReply(foe, reply({ signature: true, trigger: "contact" }));
    addReply(foe, reply({ signature: true, kind: "ongoing" }));
    const r = act(state, actor, foe, { passiveSignatures: true });
    expect(get(r.state, foe.id).passiveSignatureSpent).toBeUndefined();
    expect(get(r.state, foe.id).signatureSpent).toBe(false);
  });
  it("a spent signature on a persistent companion can fire again in the next encounter", () => {
    const { state, actor, foe } = table();
    addReply(actor, reply({ signature: true }));
    const first = act(state, foe, actor, { passiveSignatures: true });
    expect(get(first.state, actor.id).passiveSignatureSpent).toEqual([true]);
    first.state.phase = "camp";
    const next = command(first.state, { kind: "advance" });
    expect(get(next, actor.id).passiveSignatureSpent).toEqual([false]);
    const second = act(next, next.enemies[0], get(next, actor.id), { passiveSignatures: true });
    expect(events(second, "react").some((e) => e.actorId === actor.id)).toBe(true);
    expect(get(second.state, actor.id).passiveSignatureSpent).toEqual([true]);
    expect(get(second.state, actor.id).signatureSpent).toBe(false);
  });
});

describe("T08-canceled-release", () => {
  it.each([{ acted: [] }, { acted: ["charger"] }])("blocks one stale release after interruption regardless of classic acted compensation: %j", ({ acted }) => {
    const { state, actor, foe } = table();
    foe.id = "charger";
    foe.moves = [move([harm()], { preparation: "prolonged" })];
    foe.charge = actor.id;
    foe.chargeMove = 0;
    actor.moves = [move([harm({ type: "displace", support: "displace" })])];
    const first = resolveAct(state, actor.id, { move: 0, target: foe.id }, { canceledRelease: true }, acted);
    const charger = get(first.state, foe.id);
    expect(charger.canceledRelease).toBe(true);
    expect(charger.charge).toBeNull();
    expect(charger.recovery).toBe(0);
    const blocked = act(first.state, foe, actor, { canceledRelease: true });
    expect(events(blocked, "blocked")).toHaveLength(1);
    expect(events(blocked, "charge")).toHaveLength(0);
    expect(get(blocked.state, foe.id).canceledRelease).toBeUndefined();
    const next = act(blocked.state, foe, actor, { canceledRelease: true });
    expect(events(next, "charge")).toHaveLength(1);
    // Re-evaluating identical input is pure, with no duplicate opening/mutation.
    expect(act(first.state, foe, actor, { canceledRelease: true })).toEqual(blocked);
  });
  it("consumes canceled release and reaction stun together, without an extra recovery opportunity", () => {
    const { state, actor, foe } = table();
    actor.moves = [move([harm()], { preparation: "prolonged" })];
    actor.charge = foe.id;
    actor.chargeMove = 0;
    foe.moves = [move([status("stunned", "shock")])];
    const broken = act(state, foe, actor, { canceledRelease: true, expiryAtClose: true });
    const blocked = act(broken.state, actor, foe, { canceledRelease: true, expiryAtClose: true });
    expect(get(blocked.state, actor.id).conditions).toEqual([]);
    expect(get(blocked.state, actor.id).recovery).toBe(0);
    expect(events(act(blocked.state, actor, foe, { canceledRelease: true }), "charge")).toHaveLength(1);
  });
  it("completed release retains its one-opportunity recovery before another charge start", () => {
    const { state, actor, foe } = table();
    actor.moves = [move([harm()], { preparation: "prolonged" })];
    const start = act(state, actor, foe, { canceledRelease: true });
    const released = act(start.state, actor, foe, { canceledRelease: true });
    expect(events(released, "hit")).toHaveLength(1);
    expect(get(released.state, actor.id).recovery).toBe(1);
    const recovery = act(released.state, actor, foe, { canceledRelease: true });
    expect(events(recovery, "blocked")).toHaveLength(1);
    expect(events(act(recovery.state, actor, foe, { canceledRelease: true }), "charge")).toHaveLength(1);
  });
  it("a closing release blocked by binding consumes that release immediately", () => {
    const { state, actor, foe } = table();
    actor.moves = [move([harm()], { preparation: "prolonged", approach: "closing" })];
    actor.charge = foe.id;
    actor.chargeMove = 0;
    actor.conditions = [condition("restrained", "binding")];
    actor.bound = 1;
    const blocked = act(state, actor, foe, { canceledRelease: true, expiryAtClose: true });
    const changed = get(blocked.state, actor.id);
    expect(changed.charge).toBeNull();
    expect(changed.canceledRelease).toBeUndefined();
    expect(changed.recovery).toBe(0);
    expect(events(act(blocked.state, actor, foe, { canceledRelease: true }), "charge")).toHaveLength(1);
  });
  it.each(["hit", "tick"])("prunes a charge on KO by %s without inventing a broken event", (cause) => {
    const { state, actor, foe } = table();
    actor.charge = foe.id;
    actor.chargeMove = 0;
    actor.hp = 1;
    let r;
    if (cause === "tick") {
      actor.conditions = [condition("burning", "degrading", { element: "fire" })];
      r = act(state, actor, foe, { canceledRelease: true });
    } else r = act(state, foe, actor, { canceledRelease: true });
    expect(get(r.state, actor.id).charge).toBeNull();
    expect(get(r.state, actor.id).chargeMove).toBe(-1);
    expect(events(r, "broken")).toHaveLength(0);
    expect(act(r.state, actor, foe, { canceledRelease: true }).frames).toEqual([]);
  });
});

describe("C04-refresh-merge (unchanged shared effect path)", () => {
  it.each([false, true])("retains first innate scope and metadata with expiryAtClose=%s", (expiryAtClose) => {
    const { state, actor, foe } = table();
    const first = condition("protected", "guarding", { remaining: Infinity, sustained: true,
      element: "ice", removable: ["warming"],
      protection: { type: "harm", mechanism: "impact", degree: "resistant" } });
    const second = condition("protected", "guarding", { remaining: Infinity,
      protection: { type: "displace", degree: "immune" } });
    actor.conditions = [first, second];
    actor.moves = [move([status("protected", "guarding", { recipient: "self", opportunities: 4,
      sustained: false, statusElement: "fire", removable: ["cleansing"], intensity: 80,
      protection: { type: "harm", mechanism: "elemental", element: "fire", degree: "immune" } })])];
    const r = act(state, actor, foe, { expiryAtClose });
    expect(get(r.state, actor.id).conditions).toEqual([
      { ...first, intensity: 80, source: actor.id }, second,
    ]);
  });
});
