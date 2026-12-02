// Tier: immersive. Approved pass-1 storyboard and pass-5 brief: one fixed play screen.
import React, {
  useEffect,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { Link } from "react-router";
import {
  BookOpen,
  ScrollText,
  Shield,
  Swords,
  Hourglass,
  Menu,
  Ban,
  Skull,
  ArrowRight,
  Snail,
  Rabbit,
  Moon,
  Link2,
  Sparkles,
  Ghost,
  EyeOff,
  Zap,
  Eye,
  RotateCcw,
  FlaskConical,
  Droplet,
  Thermometer,
  Flame,
  Snowflake,
  HeartPulse,
  Target as TargetIcon,
  BrickWall,
  Undo2,
  Magnet,
  Volume2,
  VolumeX,
  ChevronDown,
} from "lucide-react";
import {
  blendMoves,
  isBlendPace,
  type BlendPace,
  type BlendRun,
  type BlendFrame,
  type BlendCommand,
} from "@xalians/rules/dungeon/blend";
import { type Unit, moveAt, damagePreview } from "@xalians/rules/dungeon";
import { Portrait, GroupIcon } from "../powerworksVisuals";
import { readPace, savePace } from "./pace";
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group";
import { Button } from "@/components/ui/button";
import { SkipLink } from "@/components/system/a11y";
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import {
  displayHP,
  comparison,
  allUnits,
  letter,
  rowFacts,
  timeline,
  effectWords,
  conditionWords,
  forecast,
  threatWords,
  threatHP,
  effectIntro,
  frameState,
  frameWords,
  playbackActor,
  statusMark,
  shortStatus,
  shortAct,
  recoveryAmounts,
  introLine,
  intentWords,
  replyCauses,
  rollWords,
  squadOrder,
  aimGroups,
  movePrice,
  type ResultRow,
} from "./view";
import {
  freshSession,
  restoreSession,
  saveSession,
  applyCommand,
  claim,
  SAVE_KEY,
  type Session,
} from "./session";
import { paceFrames, type PlaybackFrame } from "./playback";
import {
  createPowerworksSound,
  type SoundEvent,
} from "@/lib/sfx/powerworksSound";
import { powerworksAnalytics } from "@/lib/gameAnalytics";
import { arrivalSounds, frameSounds } from "./sound";

export function RetainedDialog({
  open,
  children,
}: {
  open: boolean;
  children: React.ReactNode;
}) {
  const retained = useRef(children);
  if (open) retained.current = children;
  return <>{retained.current}</>;
}

function Art({ u }: { u: Unit }) {
  return (
    <span className="block h-full w-full [&_.pw-portrait]:block [&_.pw-portrait]:h-full [&_.pw-portrait]:w-full [&_img]:h-full [&_img]:w-full [&_img]:object-contain [&_svg]:h-full [&_svg]:w-full [&_.pw-species-art]:h-full [&_.pw-species-art]:w-full">
      <Portrait u={u} small />
    </span>
  );
}
function StatusIcon({
  status,
  group,
}: {
  status?: string;
  group?: Parameters<typeof GroupIcon>[0]["group"];
}) {
  const Icon = (
    {
      harm: Swords,
      displacement: Magnet,
      ward: Shield,
      restoration: HeartPulse,
      clearing: RotateCcw,
      reaction: Undo2,
      slowed: Snail,
      hasted: Rabbit,
      sedated: Moon,
      restrained: Link2,
      paralyzed: Link2,
      frozen: Snowflake,
      pinned: Link2,
      buried: Link2,
      entranced: Sparkles,
      frightened: Ghost,
      concealed: EyeOff,
      stunned: Zap,
      blinded: Eye,
      disoriented: RotateCcw,
      corroding: FlaskConical,
      poisoned: Droplet,
      overheated: Thermometer,
      burning: Flame,
      chilled: Snowflake,
      mending: HeartPulse,
      focused: TargetIcon,
      protected: Shield,
      shielded: Shield,
      reinforced: BrickWall,
    } as Record<string, typeof Shield>
  )[status ?? ""];
  return Icon ? (
    <Icon className="size-3.5" />
  ) : (
    <GroupIcon group={group ?? "guarding"} />
  );
}
function Target({ run, id }: { run: BlendRun; id: string }) {
  const u = allUnits(run).find((x) => x.id === id);
  return u ? (
    <span
      className="inline-flex shrink-0 items-center gap-0.5"
      aria-label={`Target ${u.name}${
        letter(run, id) ? " " + letter(run, id) : ""
      }`}
    >
      {u.enemy && (
        <span className="inline-block h-4 w-4">
          <Art u={u} />
        </span>
      )}
      <b>
        {u.enemy
          ? letter(run, id)
          : { Vo: "Volt", Ve: "Vesper", H: "Hippo", B: "Bio" }[id] ?? u.name}
      </b>
    </span>
  ) : (
    <Ban className="size-3.5" aria-label="No target" />
  );
}
function Threat({
  data,
  actorId,
  recipient,
}: {
  data: ReturnType<typeof forecast>["data"];
  actorId: string;
  recipient: string;
}) {
  const effects =
    data?.intents
      .find((i) => i.actorId === actorId)
      ?.effects.filter((e) => e.targetId === recipient && e.effect.status) ??
    [];
  return (
    <span
      className="inline-flex items-center gap-0.5 whitespace-nowrap font-legend"
      aria-label={threatWords(data, actorId, recipient)}
    >
      <span>{threatHP(data, actorId, recipient)}</span>
      {effects.map((e, i) => (
        <span
          key={i}
          className="inline-flex items-center gap-1"
          aria-label={effectWords(e)}
        >
          <StatusIcon status={e.effect.status} group={e.effect.group} />
          <span>{shortStatus(e.effect.status ?? e.effect.support)}</span>{" "}
          {e.chance === null ? "?" : `${Math.round(e.chance * 100)}%`}{" "}
          {e.duration ? `${e.duration}↻` : ""}
        </span>
      ))}
    </span>
  );
}
function Health({
  hp,
  max,
  after = hp,
  conditional = false,
  thin = false,
}: {
  hp: number;
  max: number;
  after?: number;
  conditional?: boolean;
  thin?: boolean;
}) {
  return (
    <span
      className={`relative block min-w-3 flex-1 bg-s3 ${
        thin ? "h-0.5" : "h-1.5"
      }`}
      role="img"
      aria-label={`${displayHP(hp)} health; ${
        conditional ? "conditional projection" : "projected"
      } ${displayHP(after)}`}
    >
      <span
        className="absolute inset-y-0 left-0 bg-ink"
        style={{ width: `${(after / max) * 100}%` }}
      />
      {after < hp && (
        <span
          className={`absolute inset-y-0 border border-ink-2 ${
            conditional ? "border-dashed" : ""
          }`}
          style={{
            left: `${(after / max) * 100}%`,
            width: `${((hp - after) / max) * 100}%`,
            background:
              "repeating-linear-gradient(135deg,var(--color-glass) 0 2px,var(--color-ink-2) 2px 3px)",
          }}
        />
      )}
    </span>
  );
}
// Branches with identical visible self results share one numbered row.
function rowDisplayKey(row: ResultRow) {
  const facts = rowFacts(row);
  return JSON.stringify({ ...facts, hp: [...new Set(facts.hp)], reason: "" });
}
export function Result({
  row,
  u,
  highlight,
  aim,
  run,
  sharedMoves,
}: {
  row: ResultRow;
  u: Unit;
  highlight: number | null;
  aim: string | null;
  run: BlendRun;
  sharedMoves?: number[];
}) {
  const facts = rowFacts(row),
    replies = replyCauses(row),
    disabled = !row.cells.some((c) => c.legal),
    mark = row.move < 0 ? "5" : row.move + 1;
  return (
    <div
      data-result={`${u.id}-${row.move}`}
      aria-label={`Move ${
        sharedMoves
          ? sharedMoves.map((i) => (i < 0 ? 5 : i + 1)).join(" and ")
          : mark
      }: ${facts.label}. ${facts.effects.map(effectWords).join("; ")}${
        replies.length ? `. ${replies.join("; ")}` : ""
      }${disabled ? `. ${facts.reason}` : ""}`}
      title={facts.reason}
      className={`relative flex min-w-0 items-center gap-0.5 border-t border-edge font-legend leading-none [&_svg]:size-3.5 ${
        highlight !== null &&
        (sharedMoves ?? [row.move]).includes(highlight) &&
        (!aim || row.cells.some((c) => c.legal && c.target === aim))
          ? "bg-viable-tint outline outline-1 outline-ink"
          : ""
      }`}
      style={{
        minHeight: 16,
        gridColumn:
          row.area ||
          !!facts.payoff ||
          !!facts.zeroReason ||
          facts.label.length > 8 ||
          replies.length > 0 ||
          facts.effects.length > 0
            ? "span 2"
            : undefined,
      }}
    >
      <span
        aria-label={`Moves ${(sharedMoves ?? [row.move])
          .map((i) => (i < 0 ? 5 : i + 1))
          .join(" and ")}`}
        className={`flex shrink-0 justify-center border border-edge-strong font-data ${
          sharedMoves && sharedMoves.length > 1 ? "px-0.5" : "w-4"
        }`}
      >
        {sharedMoves
          ? sharedMoves.map((i) => (i < 0 ? 5 : i + 1)).join(",")
          : mark}
      </span>
      <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-1">
        {disabled && <Ban aria-label={facts.reason} />}
        {(facts.effects.length > 0 || facts.conditional) &&
          facts.hp.some((h) => h !== u.hp) && (
            <span className="absolute inset-x-5 bottom-0 flex">
              <Health
                hp={u.hp}
                max={u.max}
                after={Math.min(...facts.hp)}
                conditional={facts.conditional}
                thin
              />
            </span>
          )}
        {facts.label !== "–" &&
          facts.effects.length === 0 &&
          !facts.conditional &&
          facts.hp.length > 0 &&
          facts.hp.some((h) => h !== u.hp) &&
          !facts.label.includes("+") && (
            <Health
              hp={u.hp}
              max={u.max}
              after={Math.min(...facts.hp)}
              conditional={facts.conditional}
            />
          )}
        <span
          className={
            facts.label.includes("aim ")
              ? "font-legend"
              : "whitespace-nowrap font-data"
          }
        >
          {facts.label === "Too many outcomes to show" ? (
            <>Preview limit</>
          ) : facts.label === "0" &&
            (facts.effects.length || facts.payoff) &&
            !facts.zeroReason ? (
            ""
          ) : replies.length ? (
            facts.label.includes("+") ? (
              facts.label.replace(/−[\d.]+/g, "")
            ) : (
              ""
            )
          ) : (
            facts.label
          )}
        </span>
        {replies.map((text) => (
          <span key={text} title={text} data-reply-cause>
            {text.replace(/ \([^)]*\)$/, "").replace("if aimed at", "on aim")}
          </span>
        ))}
        {facts.zeroReason && (
          <span
            className="whitespace-nowrap"
            title={`${facts.element} ${facts.zeroReason}`}
          >
            {facts.element} {facts.effects.length ? "" : facts.zeroReason}
          </span>
        )}
        {facts.effects.map((e, i) => (
          <span
            key={i}
            aria-label={effectWords(e)}
            className="inline-flex shrink-0 items-center gap-1 whitespace-nowrap"
          >
            {e.effect.support === "remove" ? (
              <>
                <RotateCcw />
                clear{" "}
                {[
                  ...new Set(
                    row.cells.flatMap(
                      (c) =>
                        c.projection?.branches.flatMap((b) =>
                          b.recipients
                            .filter((r) => r.id === u.id)
                            .flatMap((r) => r.removed.map((c) => c.status))
                        ) ?? []
                    )
                  ),
                ].join("/")}
              </>
            ) : e.effect.support === "unsupported" ? (
              <>
                <Ban />
                No effect: {shortStatus(e.effect.status ?? e.effect.type)}
              </>
            ) : e.effect.support === "protect" ? (
              <>
                <Shield />
                Half harm until next turn
              </>
            ) : e.chance === 0 ? (
              <>No {shortStatus(e.effect.status ?? e.effect.support)}</>
            ) : (
              <>
                <StatusIcon status={e.effect.status} group={e.effect.group} />
                <span>
                  {shortStatus(e.effect.status ?? e.effect.support)}
                </span>{" "}
                {e.chance === null
                  ? "?"
                  : e.chance < 1
                  ? `${Math.round(e.chance * 100)}%`
                  : ""}{" "}
                {e.duration ? `${e.duration}↻` : ""}
                {e.timing === "later-conditional" ? "?" : ""}
              </>
            )}
          </span>
        ))}
        {facts.payoff && <span>{facts.payoff}</span>}
        {facts.canceled && facts.effects.length === 0 && (
          <Skull aria-label="Knockout or charge canceled on a branch" />
        )}
      </div>
    </div>
  );
}
function boot(pace: BlendPace) {
  const seed = new URLSearchParams(location.search).get("seed");
  if (seed !== null)
    return {
      session: freshSession(
        Number.isInteger(Number(seed)) &&
          Number(seed) >= 0 &&
          Number(seed) <= 4294967295
          ? Number(seed)
          : 1,
        pace
      ),
      fresh: true,
      notice: "",
    };
  try {
    const raw = localStorage.getItem(SAVE_KEY);
    if (raw) return { session: restoreSession(raw), fresh: false, notice: "" };
  } catch {
    return {
      session: freshSession(1, pace),
      fresh: true,
      notice:
        "The saved replay is incompatible or damaged. A new local blend run has started.",
    };
  }
  return { session: freshSession(1, pace), fresh: true, notice: "" };
}
type Panel = "Guide" | "Record" | "Menu" | "Restart" | "Retreat" | null;
type Pending = {
  session: Session;
  before: BlendRun;
  frames: PlaybackFrame[];
  summary: string;
  sounded: Set<number>;
};

export default function PowerworksBlendPage({
  initialSession,
}: { initialSession?: Session } = {}) {
  const [audio] = useState(createPowerworksSound);
  const [muted, setMuted] = useState(audio.muted);
  const [analytics] = useState(() => powerworksAnalytics("blend"));
  useEffect(() => () => audio.dispose(), [audio]);
  function toggleSound() {
    const next = !audio.muted;
    audio.setMuted(next);
    setMuted(next);
    if (!next) audio.play({ kind: "tap" });
  }
  const soundControl = (
    <Button
      variant="secondary"
      size="icon"
      data-sound-toggle=""
      className="min-h-10 min-w-10"
      aria-label={muted ? "Unmute sound" : "Mute sound"}
      aria-pressed={muted}
      onClick={toggleSound}
    >
      {muted ? <VolumeX className="size-4" /> : <Volume2 className="size-4" />}
    </Button>
  );
  const [nextPace, setNextPace] = useState(readPace);
  const [booted] = useState(() =>
      initialSession
        ? { session: initialSession, fresh: false, notice: "" }
        : boot(nextPace)
    ),
    [session, setSession] = useState(booted.session);
  const [briefing, setBriefing] = useState(booted.fresh),
    [notice, setNotice] = useState(booted.notice);
  const [size, setSize] = useState({ width: innerWidth, height: innerHeight });
  const [panel, setPanel] = useState<Panel>(null),
    [selected, setSelected] = useState<number | null>(null),
    [hover, setHover] = useState<number | null>(null),
    [aim, setAim] = useState<string | null>(null);
  const [play, setPlay] = useState<Pending | null>(null),
    [beat, setBeat] = useState(0),
    [landed, setLanded] = useState(false);
  const pending = useRef<Pending | null>(null);
  const arrivalCues = useRef<SoundEvent[]>([]);
  const [inspect, setInspect] = useState(false),
    [handoff, setHandoff] = useState("");
  const [lastCauses, setLastCauses] = useState<string[]>([]);
  const [lesson, setLesson] = useState<string | null>(null);
  const [contextEffect, setContextEffect] = useState<string | null>(null);
  const [speed, setSpeed] = useState<1 | 2>(() => {
    try {
      return localStorage.getItem("xalians.powerworks.blend.speed") === "2"
        ? 2
        : 1;
    } catch {
      return 1;
    }
  });
  const [reduced, setReduced] = useState(
    () =>
      window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false
  );
  useEffect(() => {
    const resize = () => setSize({ width: innerWidth, height: innerHeight });
    window.addEventListener("resize", resize);
    const mq = window.matchMedia?.("(prefers-reduced-motion: reduce)"),
      change = () => setReduced(mq?.matches ?? false);
    mq?.addEventListener?.("change", change);
    return () => {
      window.removeEventListener("resize", resize);
      mq?.removeEventListener?.("change", change);
    };
  }, []);
  const run = session.run,
    compact = size.height <= 500,
    current = play?.frames[beat];
  const eventActorId = playbackActor(current);
  const shown =
    play && current
      ? frameState(
          play.before,
          landed
            ? current
            : beat > 0
            ? play.frames[beat - 1]
            : {
                team: run.team,
                enemies: run.enemies,
                time: run.time,
                text: "",
              },
          play.session.run
        )
      : run;
  const model = useMemo(() => comparison(run), [run]),
    incoming = useMemo(() => forecast(run), [run]);
  const actor = allUnits(run).find((u) => u.id === run.active?.actorId);
  const highlight = hover ?? selected,
    baseRail = timeline(
      shown,
      size.width,
      compact ? 32 : 56,
      play ? eventActorId : undefined
    );
  const dismissLesson = () => {
    if (lesson)
      setSession((s) => ({ ...s, seen: [...new Set([...s.seen, lesson])] }));
    setLesson(null);
  };
  useEffect(() => {
    if (briefing || play || panel || !actor) {
      setLesson(null);
      return;
    }
    const family: Record<string, string> = {
      harm: "harm",
      displace: "displacement",
      protect: "ward",
      restore: "restoration",
      remove: "clearing",
    };
    const m = highlight !== null ? moveAt(actor, highlight) : undefined;
    const visible = allUnits(run)
      .filter((u) => u.hp > 0)
      .flatMap((u) => [
        ...u.conditions.map((c) => c.status),
        ...(run.orders[u.id] && run.orders[u.id].move >= -1
          ? moveAt(u, run.orders[u.id].move).effects.map(
              (e) => e.status ?? family[e.support]
            )
          : []),
      ]);
    const next = [
      contextEffect,
      ...(m?.effects.map((e) => e.status ?? family[e.support]) ?? []),
      ...visible,
    ].find((name) => name && !session.seen.includes(name));
    setLesson(next ?? null);
  }, [
    run.active?.opportunity,
    highlight,
    contextEffect,
    briefing,
    play,
    panel,
    session.seen,
  ]);
  useEffect(() => {
    if (!lesson) return;
    const t = window.setTimeout(dismissLesson, 7000);
    return () => window.clearTimeout(t);
  }, [lesson]);
  const blocked = briefing || !!panel || !!play || run.phase !== "planning";
  const persist = (value: Session) => {
    try {
      localStorage.setItem(SAVE_KEY, saveSession(value));
    } catch {
      setNotice(
        "Browser storage is unavailable. This run lasts for this visit."
      );
    }
  };
  useEffect(() => {
    if (!briefing && !play) persist(session);
  }, [session, briefing]);
  function finish(skip = false) {
    const value = claim(pending);
    if (!value) return;
    if (skip) audio.stop();
    else if (reduced && value.frames.length) {
      const last = value.frames.at(-1)!;
      const remaining = value.frames.filter((_, i) => !value.sounded.has(i));
      const first = value.frames.indexOf(remaining[0]);
      const before =
        first > 0
          ? frameState(value.before, value.frames[first - 1], value.session.run)
          : value.before;
      for (const cue of remaining.length
        ? frameSounds(before, {
            ...last,
            events: remaining.flatMap((f) => f.events),
          })
        : [])
        arrivalCues.current.push(cue);
    }
    const prior = value.frames.at(-1)?.rail?.orders ?? value.before.orders;
    if (
      value.session.run.phase === "planning" &&
      value.session.run.enemies.some(
        (u) =>
          u.hp > 0 &&
          JSON.stringify(prior[u.id]) !==
            JSON.stringify(value.session.run.orders[u.id])
      )
    )
      arrivalCues.current.push({ kind: "intentChanged" });
    if (
      value.session.run.room !== value.before.room &&
      (skip || reduced) &&
      !value.sounded.has(0) &&
      recoveryAmounts(value.before).some((r) => r.amount > 0)
    )
      arrivalCues.current.push({ kind: "heal" });
    for (const cue of arrivalSounds(value.before, value.session.run))
      if (
        cue.kind !== "bossArrives" ||
        ((skip || reduced) && !value.sounded.has(0))
      )
        arrivalCues.current.push(cue);
    setSession((s) => ({
      ...value.session,
      seen: [...new Set([...s.seen, ...value.session.seen])],
    }));
    setHandoff(value.summary);
    setLastCauses([
      ...new Set(
        value.frames.flatMap((frame) =>
          frame.events.flatMap((f) => {
            const e = f.event;
            if (!e) return [];
            const id = e.targetId ?? e.actorId;
            const label = id ? letter(value.before, id) : "";
            if (e.kind === "status" && e.status === "slowed")
              return [`${label} delayed by Slow`];
            if (
              (e.kind === "displace" || e.kind === "broken") &&
              id &&
              allUnits(value.before).find((u) => u.id === id)?.charge != null &&
              allUnits(value.session.run).find((u) => u.id === id)?.charge ==
                null
            )
              return [
                `${label} release canceled by ${shortAct(
                  e.moveName ?? "interrupt"
                )}`,
              ];
            return [];
          })
        )
      ),
    ]);
    setPlay(null);
    setBeat(0);
    setLanded(false);
    setSelected(null);
    setHover(null);
    setAim(null);
  }
  useLayoutEffect(() => {
    if (!play) {
      for (const cue of arrivalCues.current.splice(0)) audio.play(cue);
      return;
    }
    if (!current || !landed || (reduced && !inspect) || play.sounded.has(beat))
      return;
    play.sounded.add(beat);
    if (beat === 0 && play.session.run.room !== play.before.room) {
      if (play.session.run.room === 3) audio.play({ kind: "bossArrives" });
      if (recoveryAmounts(play.before).some((r) => r.amount > 0))
        audio.play({ kind: "heal" });
    }
    const previous =
      beat > 0
        ? frameState(play.before, play.frames[beat - 1], play.session.run)
        : play.before;
    for (const cue of frameSounds(previous, current)) audio.play(cue);
  }, [session, briefing, play, beat, landed, reduced, inspect, audio]);
  useEffect(() => {
    if (!play || panel || inspect) return;
    if (reduced) {
      finish();
      return;
    }
    const timer = window.setTimeout(() => {
      if (!landed) setLanded(true);
      else if (beat + 1 < play.frames.length) {
        setBeat(beat + 1);
        setLanded(false);
      } else finish();
    }, (landed ? 400 : 180) / speed);
    return () => window.clearTimeout(timer);
  }, [play, beat, landed, speed, reduced, panel, inspect]);
  function dispatch(command: BlendCommand) {
    if (pending.current || briefing || panel) return;
    try {
      const result = applyCommand(session, command);
      analytics.transition(run, result.session.run);
      const paced = paceFrames(run, result.frames);
      const restored = command.kind === "continue" ? recoveryAmounts(run) : [];
      if (restored.length)
        paced.summary = `Recovery station: ${restored
          .map((r) => `${r.name} +${displayHP(r.amount)}`)
          .join("; ")}. ${paced.summary}`;
      setHandoff("");
      setLastCauses([]);
      setLesson(null);
      persist(result.session);
      if (paced.frames.length) {
        const value = {
          session: result.session,
          before: run,
          frames: paced.frames,
          summary: paced.summary,
          sounded: new Set<number>(),
        };
        pending.current = value;
        setPlay(value);
        setBeat(0);
        setLanded(false);
      } else {
        if (command.kind === "revive" || restored.some((r) => r.amount > 0))
          arrivalCues.current.push({ kind: "heal" });
        for (const cue of arrivalSounds(run, result.session.run))
          arrivalCues.current.push(cue);
        setSession(result.session);
        setHandoff(paced.summary);
      }
      setSelected(null);
      setHover(null);
      setAim(null);
    } catch (error) {
      setNotice(
        error instanceof Error ? error.message : "This move could not execute."
      );
    }
  }
  const choose = (move: number) => {
    if (blocked) return;
    const cells = model.cells.filter((c) => c.move === move && c.legal);
    if (!cells.length) return;
    if (selected === move && cells.length === 1)
      dispatch({
        kind: "act",
        opportunity: run.active!.opportunity,
        order: { move, target: cells[0].target },
      });
    else {
      setSelected(move);
      setHover(null);
      setAim(null);
    }
  };
  const target = (id: string) => {
    if (blocked || selected === null) return;
    if (
      model.cells.some((c) => c.move === selected && c.target === id && c.legal)
    )
      dispatch({
        kind: "act",
        opportunity: run.active!.opportunity,
        order: { move: selected, target: id },
      });
  };
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.repeat || e.altKey || e.ctrlKey || e.metaKey || panel || briefing)
        return;
      if (play) {
        if (e.code === "Space") {
          e.preventDefault();
          audio.unlock();
          finish(true);
        }
        return;
      }
      if (e.key === "Escape") {
        setSelected(null);
        return;
      }
      if (run.phase !== "planning") return;
      if (
        /^[1-5p]$/i.test(e.key) ||
        run.enemies.some(
          (u) => letter(run, u.id).toLowerCase() === e.key.toLowerCase()
        )
      ) {
        audio.unlock();
        audio.play({ kind: "tap" });
      }
      if (e.key.toLowerCase() === "p") {
        e.preventDefault();
        dispatch({
          kind: "act",
          opportunity: run.active!.opportunity,
          order: null,
        });
        return;
      }
      const n = Number(e.key);
      if (n >= 1 && n <= 5) {
        e.preventDefault();
        choose(n === 5 ? -1 : n - 1);
      }
      const enemy = run.enemies.find(
        (u) => letter(run, u.id).toLowerCase() === e.key.toLowerCase()
      );
      if (enemy) target(enemy.id);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [blocked, selected, run, panel, briefing, play]);
  function restart() {
    audio.stop();
    pending.current = null;
    setPlay(null);
    setPanel(null);
    setSession(freshSession(session.seed, nextPace));
    setBriefing(true);
    setLastCauses([]);
    setSelected(null);
    setHover(null);
    setAim(null);
  }
  const paceChoice = (
    <div className="space-y-1" data-tier="chrome">
      <p className="type-legend" id="blend-pace-label">
        Run length{briefing ? "" : " for next run"}
      </p>
      <ToggleGroup
        type="single"
        value={nextPace}
        aria-labelledby="blend-pace-label"
        className="grid w-full grid-cols-3 items-stretch"
        onValueChange={(value: string) => {
          if (!isBlendPace(value)) return;
          savePace(value);
          setNextPace(value);
          if (briefing) setSession(freshSession(session.seed, value));
        }}
      >
        {(
          [
            ["standard", "Standard", "Four sectors at full strength"],
            ["challenge", "Short (challenge)", "Faster fights, harder hits"],
            ["quick", "Short (quick)", "Fastest fights"],
          ] as const
        ).map(([value, title, description]) => (
          <ToggleGroupItem
            key={value}
            value={value}
            aria-label={title}
            aria-describedby={`blend-pace-${value}`}
            className="h-auto min-h-16 flex-col gap-1 whitespace-normal px-2 py-2 font-body normal-case tracking-normal"
          >
            <span>{title}</span>
            <span
              id={`blend-pace-${value}`}
              className="text-small font-normal text-ink-2"
            >
              {description}
            </span>
          </ToggleGroupItem>
        ))}
      </ToggleGroup>
    </div>
  );
  const selectable = (u: Unit) =>
    !blocked &&
    selected !== null &&
    model.cells.some(
      (c) => c.move === selected && c.target === u.id && c.legal
    );
  function plate(u: Unit) {
    const priorFrame = play && beat > 0 ? play.frames[beat - 1] : play?.before;
    const priorHP =
      play && landed && priorFrame
        ? [...priorFrame.team, ...priorFrame.enemies].find((x) => x.id === u.id)
            ?.hp ?? u.hp
        : u.hp;
    const rows = model.rows.filter((r) => r.recipient === u.id),
      affected =
        u.hp > 0 && (u.enemy || rows.some((r) => rowFacts(r).label !== "–"));
    const order = run.orders[u.id],
      move = order && order.move >= -1 ? moveAt(u, order.move) : null;
    const phaseIntent = intentWords(run, u, incoming.data, compact);
    const intentRecipient = move?.effects
      .filter((e) => e.support !== "unsupported")
      .every((e) => e.recipient === "self")
      ? u.id
      : order?.target;
    const isActor = play ? eventActorId === u.id : actor?.id === u.id,
      recipient =
        play && current?.events.some((f) => f.event?.targetId === u.id);
    const impactForUnit = current?.events
      .filter((f) => f.event?.targetId === u.id)
      .at(-1);
    const threats =
      incoming.data?.threats.filter(
        (t) =>
          t.recipientId === u.id &&
          !rows.some((r) =>
            rowFacts(r).payoff.startsWith(letter(run, t.actorId) + " ")
          ) &&
          t.outcomes.some((b) => {
            const r = b.recipients.find((r) => r.id === u.id)!;
            return (
              !b.resolved ||
              r.loss > 0 ||
              r.gain > 0 ||
              r.added.length > 0 ||
              r.removed.length > 0 ||
              r.refreshed.length > 0 ||
              r.wardBefore !== r.wardAfter
            );
          })
      ) ?? [];
    return (
      <div
        key={u.id}
        data-creature={u.id}
        data-active={isActor}
        className={`relative flex min-w-0 flex-1 flex-col items-end ${
          u.hp <= 0 ? "grayscale" : ""
        }`}
        style={{
          maxWidth: u.enemy ? (compact ? 380 : 340) : compact ? 320 : 270,
        }}
      >
        {!compact && (
          <div
            data-battle-figure={u.id}
            className={`${
              compact ? "pointer-events-none" : ""
            } shrink-0 transition-transform duration-3 motion-reduce:transition-none ${
              isActor && play && !landed ? "translate-y-1 scale-110" : ""
            }`}
            style={{
              height: compact ? 28 : u.enemy ? 100 : 90,
              width: compact ? 28 : "100%",
            }}
          >
            <Art u={u} />
          </div>
        )}
        <button
          type="button"
          data-plate={u.id}
          disabled={!selectable(u)}
          onClick={() => target(u.id)}
          onMouseEnter={() => setAim(selected !== null ? u.id : null)}
          onMouseLeave={() => setAim(null)}
          className={`relative min-h-10 min-w-0 flex-1 border bg-glass px-1 py-0 text-left text-ink focus-visible:outline-2 focus-visible:outline-viable-hi disabled:opacity-100 ${"w-full"} ${
            isActor
              ? "border-viable-hi outline outline-1 outline-ink"
              : recipient
              ? "border-ink outline outline-2 outline-ink"
              : "border-edge-strong"
          } ${selectable(u) ? "cursor-crosshair" : ""} ${
            selected !== null &&
            rows.some(
              (r) =>
                r.move === selected &&
                r.area &&
                r.cells.some(
                  (c) =>
                    c.legal &&
                    (!aim || c.target === aim) &&
                    c.projection?.effects.some((e) => e.targetId === u.id)
                )
            )
              ? "outline outline-1 outline-ink"
              : ""
          }`}
        >
          {play && recipient && landed && (
            <strong className="absolute -top-7 right-1 whitespace-nowrap bg-glass px-2 font-data text-lead">
              {u.hp !== priorHP
                ? `${
                    u.hp - priorHP > 0 ? "+" : u.hp - priorHP < 0 ? "−" : ""
                  }${displayHP(Math.abs(u.hp - priorHP))}`
                : impactForUnit
                ? shortStatus(statusMark(impactForUnit))
                : ""}
            </strong>
          )}
          <div className="flex items-center justify-between gap-1 font-legend font-semibold leading-tight">
            <span
              data-creature-name
              className="inline-flex min-w-0 items-center gap-1"
            >
              {compact && (
                <span className="inline-block h-4 w-4 shrink-0">
                  <Art u={u} />
                </span>
              )}
              {u.enemy ? `${letter(run, u.id)} · ` : ""}
              {u.name}
            </span>
            <span data-health={u.id} className="font-data">
              {u.hp <= 0 ? "Down" : displayHP(u.hp)}
            </span>
          </div>
          <div className={compact ? "my-0 flex" : "my-0.5 flex"}>
            <Health hp={priorHP} max={u.max} after={u.hp} />
          </div>
          {!play && order && (
            <div
              className="flex flex-wrap items-center justify-center gap-0.5 border-b border-edge font-legend leading-tight [&_svg]:size-3.5"
              aria-label={`Committed ${move?.name ?? "Canceled release"}`}
              onMouseEnter={() =>
                setContextEffect(
                  move?.effects.find((e) => e.status)?.status ?? null
                )
              }
              onMouseLeave={() => setContextEffect(null)}
            >
              {move?.preparation === "prolonged" ? (
                <Hourglass />
              ) : move?.effects.some((e) => e.support === "protect") ? (
                <Shield />
              ) : (
                <Swords />
              )}
              {phaseIntent ? (
                <span data-intent-phase={u.id} className="min-w-0 flex-1">
                  {phaseIntent}
                </span>
              ) : (
                <>
                  <span>{shortAct(move?.name ?? "Canceled release")}</span>
                  <ArrowRight />
                  <Target run={run} id={intentRecipient ?? order.target} />
                  <span>
                    {incoming.capped ? (
                      "Forecast limit"
                    ) : (
                      <Threat
                        data={incoming.data}
                        actorId={u.id}
                        recipient={intentRecipient ?? order.target}
                      />
                    )}
                  </span>
                </>
              )}
            </div>
          )}
          {!play && affected && (
            <div
              className={
                compact ? "grid grid-cols-2 grid-flow-dense gap-x-1" : ""
              }
            >
              {rows
                .filter((r) => u.enemy || rowFacts(r).label !== "–")
                .filter(
                  (r, i, rs) =>
                    u.enemy ||
                    !rs
                      .slice(0, i)
                      .some(
                        (other) =>
                          rowDisplayKey(other) === rowDisplayKey(r) &&
                          JSON.stringify(replyCauses(other)) ===
                            JSON.stringify(replyCauses(r))
                      )
                )
                .map((r) => (
                  <Result
                    key={r.move}
                    row={r}
                    u={u}
                    highlight={highlight}
                    aim={aim}
                    run={run}
                    sharedMoves={
                      !u.enemy
                        ? rows
                            .filter(
                              (other) =>
                                rowDisplayKey(other) === rowDisplayKey(r) &&
                                JSON.stringify(replyCauses(other)) ===
                                  JSON.stringify(replyCauses(r))
                            )
                            .map((other) => other.move)
                        : undefined
                    }
                  />
                ))}
            </div>
          )}
          {u.hp > 0 && u.conditions.length > 0 && (
            <div
              className={`flex flex-wrap items-center justify-center gap-x-1 leading-none [&_svg]:size-3.5 ${
                compact ? "font-legend" : ""
              }`}
            >
              {u.conditions.map((c, i) => (
                <span
                  key={i}
                  className="inline-flex items-center gap-0.5"
                  aria-label={`${c.status}: ${
                    compact ? conditionWords(c, u) : conditionWords(c, u)
                  }`}
                  onMouseEnter={() => setContextEffect(c.status)}
                  onMouseLeave={() => setContextEffect(null)}
                >
                  {(!compact || c.remaining !== Infinity) && (
                    <StatusIcon status={c.status} group={c.group} />
                  )}
                  {compact
                    ? conditionWords(c, u)
                        .replace("permanent", "∞")
                        .replace(" per turn", "/turn")
                        .replace(" ∞", "∞")
                        .replace(" −", "−")
                        .replace(" +", "+")
                    : conditionWords(c, u)}
                </span>
              ))}
            </div>
          )}
          {!play && !u.enemy && threats.length > 0 && (
            <div className="flex flex-wrap gap-x-0 border-t border-edge leading-tight [&_svg]:size-3.5">
              {threats.map((t) => (
                <span
                  key={t.actorId}
                  className="inline-flex items-center gap-0.5"
                >
                  <b>{letter(run, t.actorId)}</b>
                  <Swords />
                  <Threat
                    data={incoming.data}
                    actorId={t.actorId}
                    recipient={u.id}
                  />
                </span>
              ))}
            </div>
          )}
        </button>
      </div>
    );
  }
  const phaseTitle =
    run.phase === "camp"
      ? "Sector cleared"
      : run.phase === "won"
      ? "Facility cleared"
      : run.phase === "lost"
      ? "Squad defeated"
      : "Retreated";
  const realEnding = ["won", "lost", "retreated"].includes(run.phase);
  const dialogOpen =
    briefing || !!panel || (!play && (run.phase === "camp" || realEnding));
  const selectedCells = model.cells.filter(
    (c) => c.move === selected && c.legal
  );
  const slowCells = model.cells.filter(
    (c) => c.move === highlight && c.legal && (!aim || c.target === aim)
  );
  const slowBranches = slowCells
    .flatMap(
      (c) =>
        c.projection?.branches.map((b) => ({
          c,
          b,
          slowed: b.recipients.filter(
            (r) =>
              r.added.some((x) => x.status === "slowed") && r.dueAfter !== null
          ),
        })) ?? []
    )
    .sort((a, b) => b.slowed.length - a.slowed.length);
  const slowBranch = slowBranches.find((x) => x.slowed.length);
  // Put hypothetical destinations in the same spaced strip as the real slots.
  // Independent projected x coordinates can cover a real allied opportunity.
  const railEntries = [
    ...baseRail.map((slot) => ({ slot, conditional: false })),
    ...(slowBranch?.slowed.flatMap((r) => {
      const origin = baseRail.find((slot) => slot.id === r.id && !slot.ghost);
      return origin
        ? [{ slot: { ...origin, due: r.dueAfter! }, conditional: true }]
        : [];
    }) ?? []),
  ].sort(
    (a, b) =>
      a.slot.due - b.slot.due || Number(a.conditional) - Number(b.conditional)
  );
  const portraitSize = compact ? 32 : 56;
  const railWidth = (slot: (typeof baseRail)[number]) =>
    slot.intent && !slot.ghost ? (compact ? 104 : 128) : portraitSize;
  const placeEntries = (input: typeof railEntries, time: number) => {
    const entries = [...input];
    // Keep complete committed labels; trim only distant repeat portraits if needed.
    while (
      entries.reduce((n, x) => n + railWidth(x.slot) + 6, 48) >
      size.width - 12
    ) {
      const reverseIndex = [...entries]
        .reverse()
        .findIndex((x) => x.slot.ghost && !x.conditional);
      const index = reverseIndex < 0 ? -1 : entries.length - 1 - reverseIndex;
      if (index < 0) break;
      entries.splice(index, 1);
    }
    const extra = Math.max(
      0,
      size.width -
        48 -
        12 -
        entries.reduce((n, x) => n + railWidth(x.slot) + 6, 0)
    );
    const horizon = Math.max(1, ...entries.map((x) => x.slot.due - time));
    return entries.map((x, i) => ({
      ...x,
      slot: {
        ...x.slot,
        x:
          48 +
          entries.slice(0, i).reduce((n, x) => n + railWidth(x.slot) + 6, 0) +
          (extra * (x.slot.due - time)) / horizon,
      },
    }));
  };
  const placedRail = placeEntries(railEntries, shown.time);
  const rail = placedRail.filter((x) => !x.conditional).map((x) => x.slot);
  const slowRail = placedRail.filter((x) => x.conditional).map((x) => x.slot);
  const cancelTargets =
    highlight !== null
      ? shown.enemies.filter(
          (u) =>
            u.charge !== null &&
            model.cells.some(
              (c) =>
                c.move === highlight &&
                c.legal &&
                (!aim || c.target === aim) &&
                c.projection?.branches.some((b) =>
                  b.recipients.some((r) => r.id === u.id && r.canceledRelease)
                )
            )
        )
      : [];
  const commitHint =
    run.phase !== "planning"
      ? phaseTitle
      : selected === null
      ? "Choose a key to preview."
      : selectedCells.length === 1
      ? `Target or key ${selected! < 0 ? 5 : selected! + 1} again to commit.`
      : "Preview. Click a target to commit.";
  const recovery = recoveryAmounts(run);
  const priorShown = play
    ? beat > 0
      ? frameState(play.before, play.frames[beat - 1], play.session.run)
      : play.before
    : shown;
  const priorRail = placeEntries(
    timeline(priorShown, size.width, compact ? 32 : 56, eventActorId).map(
      (slot) => ({ slot, conditional: false })
    ),
    priorShown.time
  ).map((x) => x.slot);
  const causes =
    play && landed
      ? current?.events.flatMap((f) => {
          const e = f.event;
          if (!e) return [];
          let id: string | undefined,
            label = "";
          if (e.kind === "broken" || e.kind === "displace") {
            const owner = e.targetId ?? e.actorId;
            if (
              allUnits(priorShown).find((u) => u.id === owner)?.charge !==
                null &&
              allUnits(shown).find((u) => u.id === owner)?.charge === null
            ) {
              id = owner;
              label = "Charge broken";
            }
          }
          if (e.kind === "lost") {
            id = e.actorId;
            label = `${shortStatus(e.status ?? "Stun")}: turn blocked`;
          }
          if (e.kind === "status" && e.status === "slowed") {
            id = e.targetId;
            label = "Slow";
          }
          const old = priorRail.find((x) => x.id === id && !x.ghost),
            next = rail.find((x) => x.id === id && !x.ghost);
          return id && old ? [{ id, label, old, next, kind: e.kind }] : [];
        }) ?? []
      : [];
  return (
    <main
      id="main"
      tabIndex={-1}
      data-tier="immersive"
      data-blend-screen
      data-busy={!!play}
      data-phase={run.phase}
      data-beat={beat}
      data-landed={landed}
      data-event={current?.event?.kind ?? ""}
      data-status={current?.event?.status ?? ""}
      data-actor={eventActorId ?? ""}
      onClickCapture={(e) => {
        audio.unlock();
        const button = (e.target as HTMLElement).closest("button");
        if (
          button &&
          !button.disabled &&
          !button.hasAttribute("data-sound-toggle") &&
          button.textContent?.trim() !== "Skip"
        )
          audio.play({ kind: "tap" });
      }}
      className="fixed inset-0 grid overflow-hidden bg-room font-body text-small text-ink [&_svg]:shrink-0"
      style={{
        gridTemplateColumns: "minmax(0,1fr)",
        gridTemplateRows: compact
          ? `44px 56px minmax(0,1fr) ${
              play ? 84 : actor?.moves.some((m) => m.area) ? 104 : 96
            }px`
          : "44px 104px minmax(0,1fr) 112px",
      }}
    >
      <SkipLink className="text-small focus:flex focus:min-h-10 focus:min-w-10 focus:items-center" />
      <header className="flex items-center gap-2 border-b border-edge-strong bg-s1 px-2">
        <Link
          to="/"
          className="flex min-h-10 min-w-10 items-center font-legend"
        >
          ← Xalians
        </Link>
        {compact && !play && (
          <Button
            variant="secondary"
            aria-pressed={inspect}
            className="min-h-10 px-1 text-small"
            onClick={() => setInspect(!inspect)}
          >
            {inspect ? "Inspect on" : "Inspect"}
          </Button>
        )}
        <span className="font-legend leading-tight">
          Sector {shown.room + 1}/4 {compact ? "" : "· Powerworks"}
        </span>
        <div className="ml-auto min-w-0 flex-1 leading-tight" data-preview-help>
          {lesson && !play && run.phase === "planning" ? (
            <button
              type="button"
              className="min-h-11 w-full text-left"
              aria-label="Dismiss effect tip"
              onClick={dismissLesson}
            >
              {introLine(lesson)} Tap to dismiss.
            </button>
          ) : (
            <p role="status" className="truncate" title={handoff}>
              {play
                ? inspect
                  ? "Inspecting playback"
                  : "Playback"
                : run.phase !== "planning"
                ? phaseTitle
                : handoff
                ? `Since your last turn: ${handoff}`
                : commitHint}
            </p>
          )}
        </div>
        <Button
          className="min-h-10 min-w-10"
          variant="ghost"
          aria-label="Guide"
          onClick={() => setPanel("Guide")}
        >
          <span>↻ turns</span>
          <BookOpen />
        </Button>
        {!dialogOpen && soundControl}
        <Button
          className="min-h-10 min-w-10"
          variant="ghost"
          size="icon"
          aria-label="Record"
          onClick={() => setPanel("Record")}
        >
          <ScrollText />
        </Button>
        <Button
          className="min-h-10 min-w-10"
          variant="ghost"
          size="icon"
          aria-label="Menu"
          onClick={() => setPanel("Menu")}
        >
          <Menu />
        </Button>
      </header>
      <div
        className="relative border-b border-edge-strong bg-s0"
        aria-label="Timeline"
      >
        <div
          className="absolute inset-x-2 top-0 flex gap-4 font-legend leading-none"
          data-now-next
        >
          <span>
            NOW {rail[0]?.unit.name}
            {rail[0]?.unit.enemy ? ` ${letter(shown, rail[0].id)}` : ""}
          </span>
          <span>
            NEXT {rail[1]?.unit.name}
            {rail[1]?.unit.enemy ? ` ${letter(shown, rail[1].id)}` : ""}
          </span>
          {slowBranch && (
            <span data-slow-label className="truncate">
              {slowBranch.slowed.map((r) => letter(shown, r.id)).join("/")}{" "}
              Slow, if it lands →
            </span>
          )}
          {!play && actor && cancelTargets.length > 0 && (
            <span data-cancel-cause className="truncate">
              {cancelTargets.map((u) => letter(shown, u.id)).join("/")}:{" "}
              {shortAct(moveAt(actor, highlight!).name)} cancels release, if it
              lands
            </span>
          )}
          {!play && lastCauses.length > 0 && (
            <span data-last-rail-cause className="truncate">
              {lastCauses.join("; ")}
            </span>
          )}
        </div>
        <span className="absolute inset-x-6 top-1/2 border-t border-edge-strong" />
        {rail
          .filter((x) => x.charging && !x.ghost)
          .map((x, i) => (
            <React.Fragment key={`charge-${x.id}`}>
              <span
                data-charge-owner={x.id}
                className="absolute z-10 h-4 w-4 border border-ink bg-glass"
                style={{ left: 8 + i * 20, top: compact ? 46 : 82 }}
              >
                <Art u={x.unit} />
              </span>
              <div
                key={`charge-${x.id}`}
                aria-label={`${x.unit.name} charge span to release`}
                className="absolute border-t-4 border-double border-ink-2"
                style={{
                  left: 24 + i * 20,
                  width: Math.max(8, x.x + (compact ? 16 : 28) - 24 - i * 20),
                  top: compact ? 52 : 88,
                }}
              />
              <span
                className="absolute border-l border-ink-2"
                style={{
                  left: x.x + (compact ? 16 : 28),
                  top: compact ? 44 : 76,
                  height: compact ? 10 : 14,
                }}
              />
            </React.Fragment>
          ))}
        {rail.map((slot) => {
          const order = shown.orders[slot.id],
            committed =
              order && order.move >= -1 ? moveAt(slot.unit, order.move) : null,
            targetId = committed?.effects
              .filter((e) => e.support !== "unsupported")
              .every((e) => e.recipient === "self")
              ? slot.id
              : order?.target;
          const releaseTarget = allUnits(shown).find((u) => u.id === targetId);
          const releaseSlot =
            committed?.preparation === "prolonged" &&
            !slot.unit.canceledRelease &&
            !intentWords(
              shown,
              slot.unit,
              play ? undefined : incoming.data
            ).includes("blocked") &&
            releaseTarget &&
            (slot.charging ? !slot.ghost : slot.ghost);
          const releaseDamage = releaseSlot
            ? displayHP(damagePreview(slot.unit, committed!, releaseTarget!))
            : null;
          const slowRecipient = slowBranch?.slowed.find(
            (r) => r.id === slot.id
          );
          const slowSlot = slowRail.find((r) => r.id === slot.id);
          const ghost =
            slowRecipient && slowSlot
              ? {
                  x: slowSlot.x,
                  probability:
                    slowBranch!.c.projection!.effects.find(
                      (e) =>
                        e.targetId === slot.id && e.effect.status === "slowed"
                    )?.chance ?? 1,
                }
              : undefined;
          const cancelPreview =
            !play &&
            !slot.ghost &&
            slot.unit.charge !== null &&
            model.cells.some(
              (c) =>
                c.move === highlight &&
                c.legal &&
                (!aim || c.target === aim) &&
                c.projection?.branches.some((b) =>
                  b.recipients.some(
                    (r) => r.id === slot.id && r.canceledRelease
                  )
                )
            );
          return (
            <React.Fragment key={slot.key}>
              <div
                data-slot={slot.id}
                data-ghost={slot.ghost}
                aria-label={`${slot.unit.name}${
                  slot.ghost ? ", later opportunity" : ""
                }${slot.intent ? ": " + slot.intent : ""}`}
                className={`absolute border bg-glass transition-[left,opacity] duration-3 motion-reduce:transition-none ${
                  slot.ghost
                    ? "border-dashed border-ink-2"
                    : slot.id === (play ? eventActorId : actor?.id)
                    ? "border-viable-hi outline outline-1 outline-ink"
                    : "border-edge-strong"
                }`}
                style={{
                  left: slot.x,
                  top: compact ? 14 : 20,
                  width: railWidth(slot),
                  height: slot.intent && compact ? 40 : portraitSize,
                }}
              >
                <div style={{ width: portraitSize, height: portraitSize }}>
                  <Art u={slot.unit} />
                </div>
                {slot.intent && !slot.ghost && (
                  <span
                    data-committed-act={slot.id}
                    className="absolute right-0 top-0 bg-glass font-legend leading-none"
                    style={{ left: portraitSize, minHeight: portraitSize }}
                  >
                    {order?.move === -2 || slot.unit.canceledRelease
                      ? "Release interrupted"
                      : shortAct(committed!.name)}
                    {targetId &&
                      order?.move !== -2 &&
                      !slot.unit.canceledRelease && (
                        <span className="block">
                          →{" "}
                          {letter(shown, targetId) ||
                            ({ Vo: "Volt", Ve: "Vesper", H: "Hippo", B: "Bio" }[
                              targetId
                            ] ??
                              targetId)}
                        </span>
                      )}
                  </span>
                )}
                {slot.ghost && (
                  <b
                    data-repeat-badge
                    className="absolute right-0 bottom-0 bg-glass leading-none"
                  >
                    ↻
                  </b>
                )}
                {releaseSlot && (
                  <b
                    data-release-forecast={slot.id}
                    aria-label={`Release ${shortAct(
                      committed!.name
                    )}: ${releaseDamage} on ${
                      releaseTarget!.name
                    }; assumes no interruption`}
                    title={`Release ${shortAct(
                      committed!.name
                    )}: ${releaseDamage} on ${releaseTarget!.name}`}
                    className="absolute bottom-0 right-0 border-b-4 border-double border-ink bg-glass font-data leading-none"
                  >
                    {releaseDamage}
                  </b>
                )}
                {slot.unit.canceledRelease && !slot.ghost && (
                  <span
                    className="absolute inset-y-0 left-0 flex items-center justify-center bg-glass/80 font-data text-lead"
                    style={{ width: portraitSize }}
                    aria-label="Release canceled"
                  >
                    ×
                  </span>
                )}
                {cancelPreview && (
                  <span
                    data-cancel-preview={slot.id}
                    aria-label={`${shortAct(
                      moveAt(actor!, highlight!).name
                    )} would cancel this release if it lands`}
                    className="absolute inset-y-0 left-0 z-20 flex items-center border-2 border-dashed border-ink bg-glass/80 font-data text-heading"
                    style={{ width: portraitSize }}
                  >
                    ×
                  </span>
                )}
                {slot.unit.enemy && (
                  <span className="absolute -top-1 left-0 bg-glass font-data leading-none">
                    {letter(shown, slot.id)}
                  </span>
                )}
              </div>
              {ghost && !slot.ghost && (
                <>
                  <span
                    data-slow-connector={slot.id}
                    className="absolute z-20 border-b-4 border-double border-ink"
                    style={{
                      left: Math.min(slot.x, ghost.x) + (compact ? 16 : 28),
                      width: Math.max(8, Math.abs(ghost.x - slot.x)),
                      top: compact ? 52 : 90,
                    }}
                  />
                  <span
                    data-slow-old-position={slot.id}
                    className="absolute z-20 border-2 border-dashed border-ink pointer-events-none"
                    style={{
                      left: slot.x,
                      top: compact ? 14 : 20,
                      width: portraitSize,
                      height: portraitSize,
                    }}
                  />
                  <span
                    data-slow-preview={slot.id}
                    aria-label={`${
                      slot.unit.name
                    } conditional timeline shift ${Math.round(
                      ghost.probability * 100
                    )}%`}
                    className="absolute z-20 border-2 border-ink bg-s1"
                    style={{
                      left: ghost.x,
                      top: compact ? 14 : 20,
                      width: compact ? 32 : 56,
                      height: compact ? 32 : 56,
                    }}
                  >
                    <Art u={slot.unit} />
                    <b className="absolute right-0 top-0 bg-glass leading-none">
                      ?
                    </b>
                    <span className="absolute left-0 bottom-0 whitespace-nowrap bg-glass font-legend leading-none">
                      Slow
                    </span>
                  </span>
                </>
              )}
            </React.Fragment>
          );
        })}
        {causes.map((cause, i) => (
          <React.Fragment key={`${cause.id}-${cause.kind}-${i}`}>
            {cause.label === "Slow" && (
              <span
                data-slow-origin={cause.id}
                className="absolute h-8 w-8 border border-dashed border-ink bg-s0 opacity-60"
                style={{ left: cause.old.x, top: compact ? 14 : 20 }}
              >
                <Art u={cause.old.unit} />
              </span>
            )}
            <span
              data-rail-cause={cause.id}
              className="absolute z-20 bg-glass px-1 font-data leading-tight"
              style={{
                left:
                  (cause.label === "Slow" ? cause.next?.x : cause.old.x) ??
                  cause.old.x,
                top: compact ? 44 : 76,
              }}
            >
              {cause.label === "Slow" ? "→ Slow" : cause.label}
            </span>
            {cause.label !== "Slow" && (
              <span
                data-blocked-slot={cause.id}
                className="absolute z-10 flex h-8 w-8 items-center justify-center border-2 border-ink bg-glass font-data text-lead"
                style={{ left: cause.old.x, top: compact ? 14 : 20 }}
              >
                {cause.label === "Charge broken" ? "×" : <Ban />}
              </span>
            )}
          </React.Fragment>
        ))}
      </div>
      <section
        className="relative grid min-h-0 gap-0 bg-cover bg-center px-2 py-0"
        aria-label="Facility battle"
        inert={!!panel || briefing ? true : undefined}
        style={{
          gridTemplateRows: "max-content minmax(max-content,1fr)",
          gridTemplateColumns: compact ? "72px minmax(0,1fr)" : undefined,
          zoom: compact ? 0.9 : 1,
          backgroundImage: `url('/assets/powerworks/facility-angle-${
            shown.room + 1
          }.webp')`,
        }}
      >
        {compact && (
          <aside
            data-lane="figures"
            aria-label="Creature figures"
            className="row-span-2 grid grid-cols-2 content-center min-h-0 pointer-events-none"
          >
            {[...shown.enemies, ...squadOrder(shown)].map((u) => (
              <div
                key={u.id}
                data-battle-figure={u.id}
                className={`relative shrink-0 ${u.hp <= 0 ? "grayscale" : ""}`}
                style={{ width: 36, height: 36 }}
              >
                <Art u={u} />
                {u.enemy && (
                  <span className="absolute bottom-0 left-0 bg-glass font-legend leading-none">
                    {letter(shown, u.id)}
                  </span>
                )}
              </div>
            ))}
          </aside>
        )}
        <div
          data-lane="enemies"
          className="flex min-h-0 items-start justify-center gap-2"
        >
          {shown.enemies.map(plate)}
        </div>
        <div
          data-lane="squad"
          className="flex min-h-0 items-end justify-center gap-2"
        >
          {squadOrder(shown).map(plate)}
        </div>
      </section>
      <div
        className="flex min-h-0 gap-1 border-t border-edge-strong bg-s1 p-1"
        aria-label="Move keys"
        inert={!!panel || briefing ? true : undefined}
      >
        <div className="flex min-h-0 flex-1 gap-1">
          {play ? (
            <>
              <p
                aria-live="polite"
                className="flex-1 self-center leading-tight"
              >
                {current
                  ? landed
                    ? inspect
                      ? current.events.map((f, i) => (
                          <span
                            key={i}
                            className="block"
                            data-recipient-outcome
                          >
                            {frameWords(
                              i ? current.events[i - 1] : priorShown,
                              f
                            )}
                            {f.roll && (
                              <span data-recipient-roll> {rollWords(f)}</span>
                            )}
                          </span>
                        ))
                      : current.impactText
                    : current.anticipationText
                  : ""}
              </p>
              <Button
                variant="secondary"
                className="min-h-10 text-small"
                onClick={() => setInspect(!inspect)}
              >
                {inspect ? "Resume" : "Inspect"}
              </Button>
              {inspect && (
                <Button
                  variant="secondary"
                  onClick={() => {
                    if (!landed) setLanded(true);
                    else if (beat + 1 < play.frames.length) {
                      setBeat(beat + 1);
                      setLanded(false);
                    } else finish();
                  }}
                >
                  Next beat
                </Button>
              )}
              <Button
                variant="secondary"
                className="min-h-10 text-small"
                onClick={() => {
                  const n = speed === 1 ? 2 : 1;
                  setSpeed(n);
                  try {
                    localStorage.setItem(
                      "xalians.powerworks.blend.speed",
                      String(n)
                    );
                  } catch {}
                }}
              >
                {speed}x
              </Button>
              <Button
                variant="secondary"
                className="min-h-10 text-small"
                onClick={() => finish(true)}
              >
                Skip
              </Button>
            </>
          ) : actor && run.phase === "planning" ? (
            <>
              {[
                ...actor.moves.map((m, i) => ({ m, i })),
                ...(blendMoves(run).includes(-1)
                  ? [{ m: moveAt(actor, -1), i: -1 }]
                  : []),
              ].map(({ m, i }) => {
                const cells = model.cells.filter((c) => c.move === i),
                  legal = cells.some((c) => c.legal);
                return (
                  <div
                    key={m.key}
                    className="flex min-w-0 flex-1 flex-col border border-edge-strong bg-glass"
                  >
                    <button
                      key={m.key}
                      data-move={i}
                      disabled={blocked || !legal}
                      onClick={() => choose(i)}
                      onMouseEnter={() => setHover(i)}
                      onMouseLeave={() => setHover(null)}
                      onFocus={() => setHover(i)}
                      onBlur={() => setHover(null)}
                      aria-pressed={selected === i}
                      aria-describedby={`blend-price-${i}`}
                      title={
                        !legal ? cells.find((c) => c.reason)?.reason : undefined
                      }
                      aria-label={`${i < 0 ? 5 : i + 1}. ${m.name}${
                        !legal
                          ? ". " +
                            (cells.find((c) => c.reason)?.reason ??
                              "Unavailable")
                          : ""
                      }`}
                      className={`flex min-h-10 min-w-10 flex-1 shrink-0 flex-col justify-center border bg-glass px-1 pt-0.5 pb-0 text-left focus-visible:outline-2 focus-visible:outline-viable-hi ${
                        highlight === i
                          ? "border-viable-hi outline outline-1 outline-ink"
                          : "border-edge-strong"
                      } ${!legal ? "border-dashed opacity-60" : ""}`}
                    >
                      <strong
                        className={`block font-legend ${
                          compact ? "leading-none" : "leading-tight"
                        } ${!legal ? "line-through" : ""}`}
                      >
                        {i < 0 ? 5 : i + 1} · {m.name.split(" (")[0]}
                        {m.preparation === "prolonged" && (
                          <span className="text-ink-2">
                            {" "}
                            · {m.element ?? actor.element}
                          </span>
                        )}
                      </strong>
                      <span
                        data-key-consequence
                        className="block leading-tight"
                      >
                        {!legal
                          ? actor.charge !== null
                            ? `Release key ${actor.chargeMove + 1}`
                            : m.signature && actor.signatureSpent
                            ? "Spent"
                            : actor.cooldowns[i] > 0
                            ? `Resting ${actor.cooldowns[i]}↻`
                            : actor.bound && m.approach === "closing"
                            ? shortStatus(
                                actor.conditions.find(
                                  (c) => c.group === "binding"
                                )?.status ?? "restrained"
                              )
                            : "No legal aim"
                          : m.effects.some((e) => e.support === "protect")
                          ? "Half harm until next turn"
                          : ""}
                      </span>
                      {!m.area && m.preparation !== "prolonged" && (
                        <span
                          className={`block text-ink-2 ${
                            compact ? "leading-none" : "leading-tight"
                          }`}
                        >
                          {m.fallback
                            ? "Neutral"
                            : m.element
                            ? m.element[0].toUpperCase() + m.element.slice(1)
                            : actor.element[0].toUpperCase() +
                              actor.element.slice(1)}
                          {" · "}
                          {m.signature ? "once per sector" : "reusable"}
                        </span>
                      )}
                      <span
                        data-move-price
                        id={`blend-price-${i}`}
                        className="block font-legend leading-none"
                      >
                        {movePrice(
                          m,
                          actor.charge !== null && actor.chargeMove === i
                        ).map((text) => (
                          <span key={text} className="block">
                            {text}
                          </span>
                        ))}
                      </span>
                      {i === -1 && (
                        <span
                          data-fallback-note
                          className="block leading-tight"
                        >
                          Spent: fallback
                        </span>
                      )}
                      {m.signature &&
                        !actor.signatureSpent &&
                        !actor.bound &&
                        actor.moves.every(
                          (other) =>
                            other === m ||
                            !other.effects.some(
                              (e) =>
                                e.support === "harm" || e.support === "displace"
                            )
                        ) && (
                          <span
                            data-fallback-intro
                            className="block leading-tight"
                          >
                            After use: recoil fallback
                          </span>
                        )}
                    </button>
                    {m.area && (
                      <div
                        className="flex gap-x-1 px-1 font-legend leading-none"
                        aria-label={`${m.name} aim groups`}
                      >
                        {aimGroups(run, cells).map((group) => (
                          <button
                            key={group.target}
                            type="button"
                            data-aim-chip={group.label}
                            aria-label={`Aim ${
                              group.label
                            }: reaches ${group.recipients
                              .map((id) => letter(run, id))
                              .join(" and ")}`}
                            aria-pressed={
                              selected === i && aim === group.target
                            }
                            onClick={() => {
                              setSelected(i);
                              setAim(group.target);
                            }}
                            onMouseEnter={() => {
                              setHover(i);
                              setAim(group.target);
                            }}
                            onMouseLeave={() => {
                              setHover(null);
                              if (selected !== i) setAim(null);
                            }}
                            onFocus={() => {
                              setHover(i);
                              setAim(group.target);
                            }}
                            className={`min-h-11 min-w-11 border px-0.5 focus-visible:outline-2 focus-visible:outline-viable-hi ${
                              selected === i && aim === group.target
                                ? "border-viable-hi bg-viable-tint"
                                : "border-edge-strong"
                            }`}
                          >
                            {group.label} →{" "}
                            {group.recipients
                              .map((id) => letter(run, id))
                              .join("+")}
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                );
              })}
              {!compact && (
                <Button
                  variant="secondary"
                  aria-pressed={inspect}
                  title="Pause playback at each impact for inspection"
                  className="min-h-10 min-w-10 px-1 text-small"
                  onClick={() => setInspect(!inspect)}
                >
                  {inspect ? "Inspect on" : "Inspect"}
                </Button>
              )}
              <button
                className="min-h-10 min-w-10 border border-edge-strong px-1 focus-visible:outline-2 focus-visible:outline-viable-hi"
                disabled={blocked}
                onClick={() =>
                  dispatch({
                    kind: "act",
                    opportunity: run.active!.opportunity,
                    order: null,
                  })
                }
              >
                Pass
              </button>
            </>
          ) : (
            <span className="self-center">
              {phaseTitle} · {run.xp} practice experience
            </span>
          )}
        </div>
      </div>
      {notice && (
        <div
          role="alert"
          className="absolute left-2 top-12 z-40 max-w-lg border border-caution bg-s1 p-2"
        >
          {notice}
          <Button
            variant="ghost"
            className="min-h-10 text-small"
            onClick={() => setNotice("")}
          >
            Dismiss
          </Button>
        </div>
      )}
      <Dialog
        open={dialogOpen}
        onOpenChange={(open: boolean) => {
          if (!open && panel) setPanel(null);
        }}
      >
        <DialogContent
          showCloseButton={false}
          style={{
            color: "var(--color-ink)",
            gridTemplateRows: "auto minmax(0,1fr)",
          }}
          className={`max-h-[calc(100dvh-1rem)] gap-2 overflow-hidden p-4 text-small [&_button]:min-h-10 [&_button]:min-w-10 [&_button]:text-small ${
            panel === "Guide" && compact ? "sm:max-w-3xl" : ""
          }`}
        >
          <RetainedDialog open={dialogOpen}>
            <div>
              <div className="flex items-center justify-between gap-2">
                <DialogTitle>
                  {panel ?? (briefing ? "Powerworks" : phaseTitle)}
                </DialogTitle>
                <div className="ml-auto flex items-center gap-2">
                  {soundControl}
                  {panel && (
                    <Button variant="secondary" onClick={() => setPanel(null)}>
                      Close
                    </Button>
                  )}
                </div>
              </div>
              <DialogDescription>
                {panel === "Record"
                  ? "Every resolved beat, by sector."
                  : panel === "Guide"
                  ? "The marks stay the same at both sizes."
                  : briefing
                  ? "Fight your way through the dungeon, one battle at a time, and take down the boss."
                  : panel
                  ? "Local blend run controls."
                  : `${run.xp} practice experience · ${run.revival} ${
                      run.revival === 1 ? "revival" : "revivals"
                    } left.`}
              </DialogDescription>
            </div>
            <div className="min-h-0 space-y-1 overflow-y-auto" data-dialog-body>
              {panel === "Guide" ? (
                <>
                  <p>
                    Key previews; target commits. One target: press the key
                    twice. P passes; Space skips.
                  </p>
                  <div
                    className="flex flex-wrap gap-x-3 gap-y-1"
                    data-timeline-key
                  >
                    <span>
                      <b className="border border-ink px-1">NOW</b> acting
                    </span>
                    <span>
                      <b className="border border-ink px-1">NEXT</b> next turn
                    </span>
                    <span>
                      <b className="border border-dashed border-ink px-1">↻</b>{" "}
                      repeat
                    </span>
                    <span>
                      <b className="border-2 border-ink px-1">? → Slow</b>{" "}
                      conditional destination
                    </span>
                    <span>
                      <b className="border-b-4 border-double border-ink px-1">
                        27
                      </b>{" "}
                      release hit
                    </span>
                    <span>
                      <b className="border border-ink px-1">×</b> canceled
                      release
                    </span>
                    <span className="inline-flex gap-1">
                      <Ban className="size-3.5" /> lost turn
                    </span>
                  </div>
                  <p>
                    Aim chips show whole groups. Dash = no change; 0 = matchup
                    or immunity. Crossed keys are unavailable.
                  </p>
                  <p data-aim-example>
                    <b className="border border-ink px-1">Aim B → A+B+C</b> hits
                    A, B and C together. <b>aim A: +2; aim B: 0</b> means
                    healing depends on your aim, without a random roll.
                  </p>
                  <p>
                    ↻ = own turns; ∞ = permanent. Release assumes no
                    interruption. Inspect pauses each beat.
                  </p>
                  <details className="group border border-edge-strong bg-glass px-2">
                    <summary className="flex min-h-10 cursor-pointer items-center justify-between gap-2 font-legend">
                      Effect reference{" "}
                      <ChevronDown className="size-4 group-open:rotate-180" />
                    </summary>
                    <div className="space-y-2">
                      {Object.entries(effectIntro).map(([name, text]) => (
                        <p key={name}>
                          <b>{shortStatus(name)}:</b> {text}
                        </p>
                      ))}
                    </div>
                  </details>
                </>
              ) : panel === "Record" ? (
                <ol>
                  {session.record.map((r) => (
                    <li key={r.id} className="border-t border-edge py-1">
                      Sector {r.room + 1}: {r.text}
                      {r.frame?.roll && (
                        <span className="block" data-recipient-roll>
                          {rollWords(r.frame)}
                        </span>
                      )}
                    </li>
                  ))}
                </ol>
              ) : panel === "Menu" ? (
                <div className="space-y-3">
                  {paceChoice}
                  <div className="flex gap-2">
                    <Button
                      variant="secondary"
                      onClick={() => setPanel("Restart")}
                    >
                      Restart
                    </Button>
                    <Button
                      variant="secondary"
                      disabled={run.phase !== "camp"}
                      onClick={() => setPanel("Retreat")}
                    >
                      Retreat at camp
                    </Button>
                  </div>
                </div>
              ) : panel === "Restart" ? (
                <>
                  <p>
                    Start this seed again? The current local blend run will be
                    replaced.
                  </p>
                  <Button onClick={restart}>Restart run</Button>
                </>
              ) : panel === "Retreat" ? (
                <>
                  <p>
                    Leave the facility with the practice experience earned so
                    far?
                  </p>
                  <Button
                    onClick={() => {
                      setPanel(null);
                      const result = applyCommand(session, { kind: "retreat" });
                      analytics.transition(run, result.session.run);
                      setSession(result.session);
                      persist(result.session);
                    }}
                  >
                    Retreat
                  </Button>
                </>
              ) : briefing ? (
                <>
                  <div className="flex justify-around">
                    {run.team.map((u) => (
                      <div key={u.id}>
                        <div className="h-12 w-16 [@media(max-height:440px)]:h-6">
                          <Art u={u} />
                        </div>
                        {u.name}
                      </div>
                    ))}
                  </div>
                  <p>
                    Compare the numbered results. Choose a key to preview, then
                    a target to commit. Enemies have already committed. Health
                    carries between sectors.
                  </p>
                  {paceChoice}
                  <Button
                    onClick={() => {
                      analytics.begin(run.pace ?? "standard");
                      arrivalCues.current.push(
                        { kind: "runStart" },
                        { kind: "yourTurn" }
                      );
                      setBriefing(false);
                    }}
                  >
                    Begin
                  </Button>
                </>
              ) : run.phase === "camp" ? (
                <>
                  {recovery.length > 0 && (
                    <p>
                      On Continue, the recovery station restores the amounts
                      shown below.
                    </p>
                  )}
                  <div className="space-y-1">
                    {run.team.map((u) => (
                      <div key={u.id} className="flex items-center gap-2">
                        <span className="flex-1">
                          {u.name}: {displayHP(u.hp)}/{displayHP(u.max)}
                          {recovery.length > 0 &&
                            ` · +${displayHP(
                              recovery.find((r) => r.id === u.id)!.amount
                            )} → ${displayHP(
                              recovery.find((r) => r.id === u.id)!.after
                            )}`}
                        </span>
                        {u.hp <= 0 && run.revival > 0 && (
                          <Button
                            variant="secondary"
                            onClick={() =>
                              dispatch({ kind: "revive", id: u.id })
                            }
                          >
                            Revive {u.name}
                          </Button>
                        )}
                      </div>
                    ))}
                  </div>
                  <div className="flex gap-2">
                    <Button
                      className="flex-1"
                      onClick={() => dispatch({ kind: "continue" })}
                    >
                      Continue
                    </Button>
                    <Button
                      className="flex-1"
                      variant="secondary"
                      onClick={() => setPanel("Retreat")}
                    >
                      Retreat
                    </Button>
                    <Button
                      className="flex-1"
                      variant="secondary"
                      onClick={() => setPanel("Record")}
                    >
                      Record
                    </Button>
                  </div>
                </>
              ) : realEnding ? (
                <>
                  <p>
                    {run.ended === "outlasted"
                      ? "The facility outlasted the squad."
                      : run.phase === "won"
                      ? "All four sectors cleared."
                      : run.phase === "lost"
                      ? "Every companion has fallen."
                      : "The squad left the facility."}
                  </p>
                  <div className="flex gap-2">
                    <Button onClick={restart}>Play again</Button>
                    <Button
                      variant="secondary"
                      onClick={() => setPanel("Record")}
                    >
                      Record
                    </Button>
                  </div>
                </>
              ) : null}
            </div>
          </RetainedDialog>
        </DialogContent>
      </Dialog>
    </main>
  );
}
