// Tier: immersive. The approved December 3 arena contract governs this play screen.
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
import { Arena, readStage, STAGE_KEY } from "./arena";
import { visualResultsEnabled, observedCaption } from "./visualResults";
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
          data-result-label
          className={
            facts.label.includes("aim ")
              ? "font-legend"
              : "whitespace-nowrap font-legend"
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
  const [stageMode, setStageMode] = useState(readStage);
  const [cameraHeld, setCameraHeld] = useState(false);
  const [cameraMoving, setCameraMoving] = useState(false);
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
  const model = useMemo(() => comparison(run, false), [run]);
  const actor = allUnits(run).find((u) => u.id === run.active?.actorId);
  const highlight = hover ?? selected;
  const cameraFull = !!play || briefing;
  const [cameraPose, setCameraPose] = useState(cameraFull);
  const cameraState = useRef(cameraFull);
  useLayoutEffect(() => {
    if (reduced || stageMode === "fixed") {
      cameraState.current = cameraFull;
      setCameraPose(cameraFull);
      setCameraHeld(false);
      setCameraMoving(false);
      return;
    }
    if (cameraState.current === cameraFull) return;
    cameraState.current = cameraFull;
    setCameraHeld(true);
    let second = 0,
      timer = 0;
    // Commit the new act/grid before moving the composited stage. Two paints
    // keep synchronous projection and React work outside the camera interval.
    const first = requestAnimationFrame(() => {
      second = requestAnimationFrame(() => {
        setCameraPose(cameraFull);
        setCameraMoving(true);
        timer = window.setTimeout(() => {
          setCameraMoving(false);
          setCameraHeld(false);
        }, 320);
      });
    });
    return () => {
      cancelAnimationFrame(first);
      cancelAnimationFrame(second);
      window.clearTimeout(timer);
    };
  }, [cameraFull, stageMode, reduced]);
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
      .flatMap((u) => u.conditions.map((c) => c.status));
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
  const blocked =
    briefing || !!panel || !!play || cameraHeld || run.phase !== "planning";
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
    if (!play || panel || inspect || cameraHeld) return;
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
  }, [play, beat, landed, speed, reduced, panel, inspect, cameraHeld]);
  function dispatch(command: BlendCommand) {
    if (
      pending.current ||
      briefing ||
      panel ||
      (command.kind === "act" && cameraHeld)
    )
      return;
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
    setSelected(move);
    setHover(null);
    setAim(
      cells.length === 1 ||
        (actor &&
          moveAt(actor, move).effects.every((e) => e.recipient === "self"))
        ? cells[0].target
        : null
    );
  };
  const target = (id: string) => {
    if (blocked || selected === null) return;
    if (
      model.cells.some((c) => c.move === selected && c.target === id && c.legal)
    )
      setAim(id);
  };
  function confirm() {
    if (blocked || selected === null || !aim) return;
    dispatch({
      kind: "act",
      opportunity: run.active!.opportunity,
      order: { move: selected, target: aim },
    });
  }
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (
        e.defaultPrevented ||
        e.repeat ||
        e.altKey ||
        e.ctrlKey ||
        e.metaKey ||
        panel ||
        briefing ||
        document.querySelector('[role="dialog"]')
      )
        return;
      if (cameraHeld) return;
      if (play) {
        if (e.code === "Space") {
          e.preventDefault();
          audio.unlock();
          finish(true);
        }
        return;
      }
      if (e.key === "Enter" && selected !== null && aim) {
        e.preventDefault();
        confirm();
        return;
      }
      if (e.key === "Escape") {
        setAim(null);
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
  }, [blocked, selected, aim, run, panel, briefing, play]);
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
  const recovery = recoveryAmounts(run);
  const priorShown = play
    ? beat > 0
      ? frameState(play.before, play.frames[beat - 1], play.session.run)
      : play.before
    : shown;
  return (
    <main
      id="main"
      tabIndex={-1}
      data-tier="immersive"
      data-blend-screen
      data-stage-mode={stageMode}
      data-camera-held={cameraHeld}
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
      className="fixed inset-0 overflow-hidden bg-room font-body text-small text-ink [&_svg]:shrink-0"
    >
      <SkipLink />
      <header className="absolute inset-x-0 top-0 z-40 flex h-11 items-center gap-1 border-b border-edge-strong bg-s1 px-2 [&_button]:min-h-11 [&_button]:min-w-11">
        <Link
          to="/"
          aria-label="Leave Powerworks"
          className="flex min-h-11 min-w-11 items-center"
        >
          Exit
        </Link>
        <h1
          data-preview-help
          className="min-w-0 flex-1 whitespace-nowrap font-legend text-arena leading-none sm:text-small"
        >
          Sector {shown.room + 1}/4 ·{" "}
          {run.phase !== "planning"
            ? phaseTitle
            : play
            ? allUnits(shown).find((u) => u.id === eventActorId)?.enemy
              ? "Enemy turn"
              : "Your act"
            : selected !== null
            ? "Aiming"
            : "Your turn"}
        </h1>
        {!play && actor && run.phase === "planning" && (
          <Button
            variant="ghost"
            className="px-1"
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
          </Button>
        )}
        <Button
          variant="ghost"
          size="icon"
          aria-label="Guide"
          className="hidden sm:flex"
          onClick={() => setPanel("Guide")}
        >
          <BookOpen className="size-4" />
        </Button>
        {!dialogOpen && soundControl}
        <Button
          variant="ghost"
          size="icon"
          aria-label="Record"
          className="hidden sm:flex"
          onClick={() => setPanel("Record")}
        >
          <ScrollText className="size-4" />
        </Button>
        <Button
          variant="ghost"
          size="icon"
          aria-label="Menu"
          onClick={() => setPanel("Menu")}
        >
          <Menu className="size-4" />
        </Button>
      </header>
      <Arena
        visualResults={visualResultsEnabled()}
        before={landed ? priorShown : undefined}
        run={run}
        shown={shown}
        cells={model.cells}
        actor={actor}
        actingId={eventActorId}
        selected={selected}
        aim={aim}
        blocked={blocked}
        moving={cameraMoving}
        held={cameraHeld}
        mode={stageMode}
        full={cameraPose}
        reduced={reduced}
        width={size.width}
        height={size.height}
        busy={!!play}
        events={landed ? current?.events : []}
        log={[
          ...session.record.map((r) => r.text),
          ...(play
            ? play.frames
                .slice(0, beat + (landed ? 1 : 0))
                .map((f) => f.impactText)
            : []),
        ]}
        onAim={(move, id) => {
          if (!blocked) {
            setSelected(move);
            setAim(id);
            setHover(null);
          }
        }}
        onHover={setHover}
        onBack={() => {
          setSelected(null);
          setAim(null);
        }}
        onConfirm={confirm}
        onPass={() =>
          dispatch({
            kind: "act",
            opportunity: run.active!.opportunity,
            order: null,
          })
        }
        playback={
          <div
            className={
              inspect
                ? "flex h-full flex-col gap-1"
                : "flex h-full items-start gap-2"
            }
          >
            <p
              aria-live="polite"
              data-act-line
              className="min-h-0 min-w-0 flex-1 overflow-y-auto leading-tight"
            >
              {current
                ? landed
                  ? visualResultsEnabled()
                    ? observedCaption(current)
                    : inspect
                    ? current.events.map((f, i) => (
                        <span key={i} data-recipient-outcome className="block">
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
            <div className="flex shrink-0 self-end justify-end gap-2 [&_button]:min-h-11 [&_button]:min-w-11">
              {inspect && (
                <Button
                  variant="secondary"
                  onClick={() => {
                    if (!landed) setLanded(true);
                    else if (play && beat + 1 < play.frames.length) {
                      setBeat(beat + 1);
                      setLanded(false);
                    } else finish();
                  }}
                >
                  Next beat
                </Button>
              )}
              <Button variant="secondary" onClick={() => finish(true)}>
                Skip
              </Button>
            </div>
          </div>
        }
      />
      {lesson && !play && run.phase === "planning" && (
        <button
          data-effect-tip
          className="sr-only"
          aria-label="Dismiss effect tip"
          onClick={dismissLesson}
        >
          {introLine(lesson)} Tap to dismiss.
        </button>
      )}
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
          className={`max-h-[calc(100dvh-1rem)] gap-2 overflow-hidden p-4 text-small [&_.type-legend]:text-small [&_button]:min-h-11 [&_button]:min-w-11 [&_button]:text-small ${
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
                    Tap a result or target chip to pick the move and target,
                    then Confirm to commit. Tapping another creature retargets.
                    Back returns to the grid. Keys 1 to 5 select a move; Enter
                    confirms an aim. P passes; Space skips.
                  </p>
                  <p data-timeline-key>
                    The timeline shows turn order from left to right. The acting
                    creature has a floor light. Enemy plans stay hidden. A named
                    wind-up shows a charge already in progress, with no target
                    or predicted hit.
                  </p>
                  <p>
                    Each move shows its current effect on every enemy. Identical
                    results share one cell with a face chip for each target;
                    different area aims name every reached enemy. A hatched
                    health bar marks the loss. A chance is an attempt, with a
                    separate roll for each affected enemy.
                  </p>
                  <p>
                    Friendly help appears on the squadmate in the arena.
                    Reaction costs and healing appear at the affected creature's
                    feet. Status chips stay until their conditions end. Move
                    info explains rest, duration, failure and availability.
                  </p>
                  <p>
                    Inspect in the menu pauses playback at each impact. The
                    Record keeps every resolved beat and roll. Camera follows
                    the action; Fixed keeps one frame throughout.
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
                  <div className="flex gap-2 sm:hidden">
                    <Button
                      variant="secondary"
                      onClick={() => setPanel("Guide")}
                    >
                      <BookOpen className="size-4" /> Guide
                    </Button>
                    <Button
                      variant="secondary"
                      onClick={() => setPanel("Record")}
                    >
                      <ScrollText className="size-4" /> Record
                    </Button>
                  </div>
                  <Button
                    variant="secondary"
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
                    aria-pressed={inspect}
                    onClick={() => setInspect(!inspect)}
                  >
                    {inspect ? "Inspect on" : "Inspect"}
                  </Button>
                  {paceChoice}
                  <div data-tier="chrome">
                    <p className="type-legend" id="blend-stage-label">
                      Stage
                    </p>
                    <ToggleGroup
                      type="single"
                      value={stageMode}
                      aria-labelledby="blend-stage-label"
                      onValueChange={(value: string) => {
                        if (value !== "camera" && value !== "fixed") return;
                        setStageMode(value);
                        setCameraHeld(false);
                        try {
                          localStorage.setItem(STAGE_KEY, value);
                        } catch {}
                      }}
                    >
                      <ToggleGroupItem
                        value="camera"
                        className="min-h-11 min-w-20"
                      >
                        Camera
                      </ToggleGroupItem>
                      <ToggleGroupItem
                        value="fixed"
                        className="min-h-11 min-w-20"
                      >
                        Fixed
                      </ToggleGroupItem>
                    </ToggleGroup>
                  </div>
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
                    Compare every move in the grid. Tap a result or target chip
                    to pick both move and target, then Confirm. Enemy plans stay
                    hidden; named wind-ups are visible. Health carries between
                    sectors.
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
