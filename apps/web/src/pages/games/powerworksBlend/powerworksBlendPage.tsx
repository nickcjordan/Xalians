// Tier: immersive. Approved pass-1 storyboard and pass-5 brief: one fixed play screen.
import React, { useEffect, useMemo, useRef, useState } from "react";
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
} from "lucide-react";
import {
  blendMoves,
  type BlendRun,
  type BlendFrame,
  type BlendCommand,
} from "@xalians/rules/dungeon/blend";
import { type Unit, moveAt } from "@xalians/rules/dungeon";
import { Portrait, GroupIcon } from "../powerworksVisuals";
import { Button } from "@/components/ui/button";
import { SkipLink } from '@/components/system/a11y';
import {
  Dialog,
  DialogContent,
  DialogTitle,
  DialogDescription,
} from "@/components/ui/dialog";
import {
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
  exposedEffects,
  effectIntro,
  frameState,
  frameWords,
  playbackActor,
  statusMark,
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
      <span className="inline-block h-5 w-5">
        <Art u={u} />
      </span>
      {u.enemy && <b>{letter(run, id)}</b>}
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
      className="inline-flex items-center gap-0.5 whitespace-nowrap"
      aria-label={threatWords(data, actorId, recipient)}
    >
      <span>{threatHP(data, actorId, recipient)}</span>
      {effects.map((e, i) => (
        <span
          key={i}
          className="inline-flex items-center gap-0.5"
          aria-label={effectWords(e)}
        >
          <StatusIcon status={e.effect.status} group={e.effect.group} />
          {e.chance === null ? "?" : `${Math.round(e.chance * 100)}%`}
          {e.duration ? `${e.duration}t` : ""}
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
      aria-label={`${hp} health; ${
        conditional ? "conditional projection" : "projected"
      } ${after}`}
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
function Result({
  row,
  u,
  highlight,
  aim,
  run,
}: {
  row: ResultRow;
  u: Unit;
  highlight: number | null;
  aim: string | null;
  run: BlendRun;
}) {
  const facts = rowFacts(row, aim),
    disabled = !row.cells.some((c) => c.legal),
    mark = row.move < 0 ? "5" : row.move + 1;
  return (
    <div
      data-result={`${u.id}-${row.move}`}
      aria-label={`Move ${mark}: ${facts.label}. ${facts.effects
        .map(effectWords)
        .join("; ")}${disabled ? `. ${facts.reason}` : ""}`}
      title={facts.reason}
      className={`relative flex min-w-0 items-center gap-0.5 border-t border-edge leading-none [&_svg]:size-3.5 ${
        highlight === row.move
          ? "bg-viable-tint outline outline-1 outline-ink"
          : ""
      }`}
      style={{
        minHeight: 17,
        gridColumn:
          row.area ||
          facts.label.length > 8 ||
          (facts.effects.length > 0 && facts.hp.some((h) => h !== u.hp))
            ? "span 2"
            : undefined,
      }}
    >
      <span className="flex w-4 shrink-0 justify-center border border-edge-strong font-data">
        {mark}
      </span>
      {disabled && <Ban aria-label={facts.reason} />}
      {row.area && u.enemy && (
        <span
          className="font-legend"
          aria-label="Aims that reach this recipient"
        >
          {[
            ...new Set(
              row.cells
                .filter(
                  (c) =>
                    c.legal &&
                    (c.projection?.effects.some(
                      (e) =>
                        e.targetId === u.id &&
                        e.effect.support !== "unsupported"
                    ) ||
                      c.projection?.branches.some((b) =>
                        b.recipients.some(
                          (r) =>
                            r.id === u.id &&
                            (r.loss ||
                              r.gain ||
                              r.added.length ||
                              r.wardBefore !== r.wardAfter)
                        )
                      ))
                )
                .map((c) => letter(run, c.target))
            ),
          ].join("/")}
          :
        </span>
      )}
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
      <span className="font-data">
        {facts.label === "Too many outcomes to show" ? (
          <>
            Too many outcomes
            <br />
            to show
          </>
        ) : facts.label === "0" && facts.effects.length ? (
          ""
        ) : (
          facts.label
        )}
      </span>
      {facts.effects.map((e, i) => (
        <span
          key={i}
          aria-label={effectWords(e)}
          className="inline-flex shrink-0 items-center gap-0.5 whitespace-nowrap"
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
              No effect: {e.effect.status ?? e.effect.type}
            </>
          ) : e.effect.support === "protect" ? (
            <>
              <Shield />½ ◷
            </>
          ) : (
            <>
              <StatusIcon status={e.effect.status} group={e.effect.group} />
              {e.chance === null ? "?" : `${Math.round(e.chance * 100)}%`}
              {e.duration ? `${e.duration}t` : ""}
              {e.timing === "later-conditional" ? "?" : ""}
            </>
          )}
        </span>
      ))}
      {facts.canceled && facts.effects.length === 0 && (
        <Skull aria-label="Knockout or charge canceled on a branch" />
      )}
    </div>
  );
}
function boot() {
  const seed = new URLSearchParams(location.search).get("seed");
  if (seed !== null)
    return {
      session: freshSession(
        Number.isInteger(Number(seed)) &&
          Number(seed) >= 0 &&
          Number(seed) <= 4294967295
          ? Number(seed)
          : 1
      ),
      fresh: true,
      notice: "",
    };
  try {
    const raw = localStorage.getItem(SAVE_KEY);
    if (raw) return { session: restoreSession(raw), fresh: false, notice: "" };
  } catch {
    return {
      session: freshSession(),
      fresh: true,
      notice:
        "The saved replay is incompatible or damaged. A new local blend run has started.",
    };
  }
  return { session: freshSession(), fresh: true, notice: "" };
}
type Panel = "Guide" | "Record" | "Menu" | "Restart" | "Retreat" | null;
type Pending = { session: Session; before: BlendRun; frames: BlendFrame[] };

export default function PowerworksBlendPage() {
  const [booted] = useState(boot),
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
    rail = timeline(
      shown,
      size.width,
      compact ? 32 : 56,
      play ? eventActorId : undefined
    );
  const newEffects = exposedEffects(run).filter(
    (e) => !session.seen.includes(e)
  );
  const teaching =
    !briefing &&
    !play &&
    !panel &&
    newEffects.length > 0 &&
    run.phase === "planning";
  const blocked =
    briefing || !!panel || teaching || !!play || run.phase !== "planning";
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
  function finish() {
    const value = claim(pending);
    if (!value) return;
    setSession(value.session);
    setPlay(null);
    setBeat(0);
    setLanded(false);
    setSelected(null);
    setHover(null);
    setAim(null);
  }
  useEffect(() => {
    if (!play || panel) return;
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
    }, (landed ? 650 : 350) / speed);
    return () => window.clearTimeout(timer);
  }, [play, beat, landed, speed, reduced, panel]);
  function dispatch(command: BlendCommand) {
    if (pending.current || briefing || teaching || panel) return;
    try {
      const result = applyCommand(session, command);
      persist(result.session);
      if (result.frames.length) {
        const value = {
          session: result.session,
          before: run,
          frames: result.frames,
        };
        pending.current = value;
        setPlay(value);
        setBeat(0);
        setLanded(false);
      } else setSession(result.session);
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
    const m = actor ? moveAt(actor, move) : null;
    const selfOnly =
      m &&
      m.effects
        .filter((e) => e.support !== "unsupported")
        .every((e) => e.recipient === "self");
    if (cells.length === 1 || selfOnly)
      dispatch({
        kind: "act",
        opportunity: run.active!.opportunity,
        order: { move, target: cells[0].target },
      });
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
      if (e.altKey || e.ctrlKey || e.metaKey || panel || briefing || teaching)
        return;
      if (play) {
        if (e.code === "Space") {
          e.preventDefault();
          finish();
        }
        return;
      }
      if (e.key === "Escape") {
        setSelected(null);
        return;
      }
      if (run.phase !== "planning") return;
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
  }, [blocked, selected, run, panel, briefing, teaching, play]);
  function restart() {
    pending.current = null;
    setPlay(null);
    setPanel(null);
    setSession(freshSession(session.seed));
    setBriefing(true);
    setSelected(null);
    setHover(null);
    setAim(null);
  }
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
    const isActor = play ? eventActorId === u.id : actor?.id === u.id,
      recipient = play && current?.event?.targetId === u.id;
    const threats =
      incoming.data?.threats.filter((t) => t.recipientId === u.id) ?? [];
    return (
      <div
        key={u.id}
        data-creature={u.id}
        data-active={isActor}
        className={`relative flex min-w-0 flex-1 items-end ${
          compact && u.hp > 0 ? "flex-row" : "flex-col"
        } ${u.hp <= 0 ? "grayscale" : ""}`}
        style={{
          flex: compact && u.hp <= 0 ? "0 0 100px" : undefined,
          maxWidth:
            compact && u.hp <= 0
              ? 100
              : u.enemy
              ? compact
                ? 380
                : 340
              : compact
              ? 320
              : 270,
        }}
      >
        <div
          className={`shrink-0 transition-transform duration-3 motion-reduce:transition-none ${
            isActor && play && !landed ? "translate-y-1 scale-110" : ""
          }`}
          style={{
            height: compact
              ? u.hp <= 0
                ? 32
                : u.enemy
                ? 66
                : 52
              : u.enemy
              ? 100
              : 90,
            width: compact ? (u.hp <= 0 ? 32 : u.enemy ? 56 : 32) : "100%",
          }}
        >
          <Art u={u} />
        </div>
        <button
          type="button"
          data-plate={u.id}
          disabled={!selectable(u)}
          onClick={() => target(u.id)}
          onMouseEnter={() => setAim(selected !== null ? u.id : null)}
          onMouseLeave={() => setAim(null)}
          className={`relative min-h-10 min-w-0 flex-1 border bg-glass px-1 py-0 text-left text-ink focus-visible:outline-2 focus-visible:outline-viable-hi disabled:opacity-100 ${
            compact ? "" : "w-full"
          } ${
            isActor
              ? "border-viable-hi outline outline-1 outline-ink"
              : recipient
              ? "border-ink outline outline-2 outline-ink"
              : "border-edge-strong"
          } ${selectable(u) ? "cursor-crosshair" : ""}`}
        >
          {play && recipient && landed && (
            <strong className="absolute -top-7 right-1 whitespace-nowrap bg-glass px-2 font-data text-lead">
              {current?.event?.amount !== undefined
                ? `${
                    u.hp - priorHP > 0 ? "+" : u.hp - priorHP < 0 ? "−" : ""
                  }${Math.abs(u.hp - priorHP)}`
                : current?statusMark(current):''}
            </strong>
          )}
          <div
            className={`flex ${
              compact && u.hp <= 0
                ? "flex-col items-start"
                : "items-center justify-between"
            } gap-1 font-legend font-semibold leading-tight`}
          >
            <span>
              {u.enemy ? `${letter(run, u.id)} · ` : ""}
              {compact
                ? u.name.replace("Maintenance ", "").replace("Security ", "")
                : u.name}
            </span>
            <span className="font-data">{u.hp <= 0 ? "Down" : u.hp}</span>
          </div>
          <div className={compact ? "my-0 flex" : "my-0.5 flex"}>
            <Health hp={priorHP} max={u.max} after={u.hp} />
          </div>
          {!play && order && (
            <div
              className="flex items-center justify-center gap-0.5 border-b border-edge leading-tight [&_svg]:size-3.5"
              aria-label={`Committed ${move?.name ?? "Canceled release"}`}
            >
              {move?.preparation === "prolonged" ? (
                <Hourglass />
              ) : move?.effects.some((e) => e.support === "protect") ? (
                <Shield />
              ) : (
                <Swords />
              )}
              <span>{compact ? "" : move?.name ?? "Canceled release"}</span>
              <ArrowRight />
              <Target run={run} id={order.target} />
              <span>
                {incoming.capped ? (
                  "Too many outcomes to show"
                ) : (
                  <Threat
                    data={incoming.data}
                    actorId={u.id}
                    recipient={order.target}
                  />
                )}
              </span>
            </div>
          )}
          {!play && affected && (
            <div
              className={
                compact ? "grid grid-cols-2 grid-flow-dense gap-x-1" : ""
              }
            >
              {rows.map((r) => (
                <Result
                  key={r.move}
                  row={r}
                  u={u}
                  highlight={highlight}
                  aim={null}
                  run={run}
                />
              ))}
            </div>
          )}
          {u.hp > 0 && u.conditions.length > 0 && (
            <div className="flex flex-wrap items-center justify-center gap-x-1 leading-tight [&_svg]:size-3.5">
              {u.conditions.map((c, i) => (
                <span
                  key={i}
                  className="inline-flex items-center gap-0.5"
                  aria-label={`${c.status}: ${
                    compact
                      ? conditionWords(c, u).replace("−25%", "¼")
                      : conditionWords(c, u)
                  }`}
                >
                  <StatusIcon status={c.status} group={c.group} />
                  {compact
                    ? c.status === "protected" ||
                      c.group === "mending" ||
                      c.group === "degrading"
                      ? conditionWords(c, u)
                          .replace("−25%", "¼")
                          .replaceAll(" ", "")
                      : c.remaining === Infinity
                      ? "∞"
                      : c.remaining + "t"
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
  const newIntro = () => {
    setSession({ ...session, seen: [...session.seen, ...newEffects] });
  };
  const phaseTitle =
    run.phase === "camp"
      ? "Sector cleared"
      : run.phase === "won"
      ? "Facility cleared"
      : run.phase === "lost"
      ? "Squad defeated"
      : "Retreated";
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
      className="fixed inset-0 grid overflow-hidden bg-room font-body text-small text-ink [&_svg]:shrink-0"
      style={{
        gridTemplateRows: compact
          ? "44px 64px minmax(0,1fr) 64px"
          : "44px 104px minmax(0,1fr) 96px",
      }}
    >
      <SkipLink className="text-small focus:flex focus:min-h-10 focus:min-w-10 focus:items-center"/>
      <header className="flex items-center gap-2 border-b border-edge-strong bg-s1 px-2">
        <Link
          to="/"
          className="flex min-h-10 min-w-10 items-center font-legend"
        >
          ← Xalians
        </Link>
        <span className="font-legend leading-tight">
          Sector {run.room + 1}/4 · Powerworks
        </span>
        <strong
          className={`ml-auto font-legend ${play ? "" : "text-viable-hi"}`}
          role="status"
        >
          {play
            ? `${
                current?.event?.kind === "tick"
                  ? "Status tick"
                  : !eventActorId
                  ? "Resolution"
                  : allUnits(shown).find((u) => u.id === eventActorId)?.enemy
                  ? "Enemy act"
                  : "Squad act"
              } · ${
                allUnits(shown).find((u) => u.id === eventActorId)?.name ??
                "Resolution"
              }`
            : actor
            ? `Your turn · ${actor.name}`
            : phaseTitle}
        </strong>
        <Button
          className="min-h-10 min-w-10"
          variant="ghost"
          size="icon"
          aria-label="Guide"
          onClick={() => setPanel("Guide")}
        >
          <BookOpen />
        </Button>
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
        <span className="absolute left-2 top-0 font-legend">NOW</span>
        <span className="absolute inset-x-6 top-1/2 border-t border-edge-strong" />
        {rail
          .filter((x) => x.charging && !x.ghost)
          .map((x) => (
            <div
              key={`charge-${x.id}`}
              aria-label={`${x.unit.name} charge span to release`}
              className="absolute top-1 border-t-4 border-double border-ink-2"
              style={{ left: 48, width: Math.max(8, x.x - 48) }}
            />
          ))}
        {rail.map((slot) => {
          const order = shown.orders[slot.id],
            targetId = order?.target;
          const previews =
            highlight === null
              ? []
              : model.cells.filter(
                  (c) =>
                    c.move === highlight &&
                    c.legal &&
                    (!aim || c.target === aim)
                );
          const shifted = previews.flatMap(
            (c) =>
              c.projection?.branches.flatMap((b) =>
                b.recipients
                  .filter(
                    (r) =>
                      r.id === slot.id &&
                      r.dueAfter !== null &&
                      r.dueBefore !== null &&
                      Math.abs(r.dueAfter - r.dueBefore) > 0.001
                  )
                  .map((r) => ({
                    x:
                      timeline(b.state, size.width, compact ? 32 : 56).find(
                        (x) => x.id === slot.id && !x.ghost
                      )?.x ?? slot.x,
                    probability: b.probability,
                  }))
              ) ?? []
          );
          const ghost = shifted[0];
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
                  top: compact ? 12 : 20,
                  width: compact ? 32 : 56,
                  height: compact ? 32 : 56,
                }}
              >
                <Art u={slot.unit} />
                {slot.unit.enemy && (
                  <span className="absolute -top-1 left-0 bg-glass font-data leading-none">
                    {letter(shown, slot.id)}
                  </span>
                )}
                {slot.intent && !slot.ghost && (
                  <span
                    className="absolute flex items-center gap-0.5 whitespace-nowrap font-data [&_svg]:size-3.5"
                    style={{ top: compact ? 32 : 56 }}
                  >
                    {order?.move === -2 ? (
                      <Ban />
                    ) : slot.charging ||
                      (order &&
                        order.move >= 0 &&
                        moveAt(slot.unit, order.move).preparation ===
                          "prolonged") ? (
                      <Hourglass />
                    ) : order &&
                      order.move >= 0 &&
                      moveAt(slot.unit, order.move).effects.some(
                        (e) => e.support === "protect"
                      ) ? (
                      <Shield />
                    ) : (
                      <Swords />
                    )}
                    {targetId && <Target run={shown} id={targetId} />}
                  </span>
                )}
              </div>
              {ghost && !slot.ghost && (
                <span
                  aria-label={`${
                    slot.unit.name
                  } conditional timeline shift ${Math.round(
                    ghost.probability * 100
                  )}%`}
                  className="absolute top-5 h-8 w-8 border-2 border-dashed border-ink bg-s1"
                  style={{
                    left: ghost.x,
                  }}
                >
                  <Art u={slot.unit} />
                </span>
              )}
            </React.Fragment>
          );
        })}
      </div>
      <section
        className="relative grid min-h-0 gap-0 bg-cover bg-center px-2 py-0"
        aria-label="Facility battle"
        inert={!!panel || briefing || teaching ? true : undefined}
        style={{
          gridTemplateRows: compact ? "55% 45%" : "56% 44%",
          backgroundImage: `url('/assets/powerworks/facility-angle-${
            run.room + 1
          }.webp')`,
        }}
      >
        <div className="flex min-h-0 items-start justify-center gap-2">
          {shown.enemies.map(plate)}
        </div>
        <div className="flex min-h-0 items-end justify-center gap-2">
          {shown.team.map(plate)}
        </div>
      </section>
      <div
        className="flex min-h-0 gap-1 border-t border-edge-strong bg-s1 p-1"
        aria-label="Move keys"
        inert={!!panel || briefing || teaching ? true : undefined}
      >
        {play ? (
          <>
            <p aria-live="polite" className="flex-1 self-center leading-tight">
              {current && play
                ? frameWords(
                    beat > 0 ? play.frames[beat - 1] : play.before,
                    current
                  )
                : current?.text}
              {current?.roll &&
                ` Roll ${current.roll.roll.toFixed(1)} / ${
                  current.roll.chance
                }%, ${current.roll.applied ? "landed" : "failed"}.`}
            </p>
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
              onClick={finish}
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
                  title={
                    !legal ? cells.find((c) => c.reason)?.reason : undefined
                  }
                  aria-label={`${i < 0 ? 5 : i + 1}. ${m.name}${
                    !legal
                      ? ". " +
                        (cells.find((c) => c.reason)?.reason ?? "Unavailable")
                      : ""
                  }`}
                  className={`min-h-10 min-w-10 flex-1 border bg-glass px-1 text-left focus-visible:outline-2 focus-visible:outline-viable-hi ${
                    highlight === i
                      ? "border-viable-hi outline outline-1 outline-ink"
                      : "border-edge-strong"
                  } ${!legal ? "border-dashed" : ""}`}
                >
                  <strong className="block font-legend leading-tight">
                    {i < 0 ? 5 : i + 1} ·{" "}
                    {m.name
                      .split(" (")[0]
                      .replace(compact ? /^Emergency / : /^$/, "")}
                  </strong>
                  <span className="block leading-tight">
                    {!legal
                      ? actor.charge !== null
                        ? `Release key ${actor.chargeMove + 1}`
                        : m.signature && actor.signatureSpent
                        ? "Spent"
                        : actor.cooldowns[i] > 0
                        ? `Resting ${actor.cooldowns[i]}t`
                        : actor.bound && m.approach === "closing"
                        ? "Bound"
                        : "No legal aim"
                      : m.effects.some((e) => e.support === "remove")
                      ? "Harm + cooling"
                      : i === -1
                      ? "Self recoil 2"
                      : m.effects.some(
                          (e) =>
                            e.support === "harm" || e.support === "displace"
                        )
                      ? "Reveals concealment"
                      : m.effects.some((e) => e.support === "protect")
                      ? "½ harm until own turn"
                      : "Keeps concealment"}
                  </span>
                  <span className="flex items-center gap-1 leading-tight text-ink-2">
                    {m.preparation === "prolonged" && (
                      <Hourglass className="size-3.5" />
                    )}
                    {m.signature ? "Once · " : ""}
                    {m.recovery}
                  </span>
                </button>
              );
            })}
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
            {phaseTitle} · {run.xp} practice XP
          </span>
        )}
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
        open={
          briefing || teaching || !!panel || (!play && run.phase !== "planning")
        }
        onOpenChange={(open: boolean) => {
          if (!open && panel) setPanel(null);
        }}
      >
        <DialogContent
          showCloseButton={false}
          className="max-h-[calc(100dvh-1rem)] gap-2 overflow-y-auto p-4 text-small [&_button]:min-h-10 [&_button]:min-w-10 [&_button]:text-small"
        >
          <DialogTitle>
            {panel ??
              (briefing ? "Powerworks" : teaching ? "New effects" : phaseTitle)}
          </DialogTitle>
          <DialogDescription>
            {panel === "Record"
              ? "Every resolved beat, by sector."
              : panel === "Guide"
              ? "Read the marks, then choose a move and its target."
              : briefing
              ? "A squad of four. Turn-based battles, sector by sector. Watch the timeline."
              : teaching
              ? "These effects are visible in the current moves, conditions, or commitments."
              : panel
              ? "Local blend run controls."
              : `${run.xp} practice XP · ${run.revival} revivals left.`}
          </DialogDescription>
          {panel === "Guide" ? (
            <div className="space-y-2">
              <p>
                Read left to right: solid portraits are next; dashed portraits
                repeat. Spacing includes a minimum gap plus waiting time. A
                double line spans a charge to its release. A dashed preview
                position is conditional.
              </p>
              <p>
                Numbers 1 to 4 match the result rows. 5 is the fallback strike
                when available. Light fill is remaining health; dark hatching is
                lost health. Dashed edges and percentages mark conditional
                outcomes. A dash means no change; a barred circle means
                unavailable. Hovering changes emphasis; all outcomes are already
                visible. A/B before an area result names the enemy aims that
                reach that recipient. Other aims leave it unchanged.
              </p>
              <p>
                Swords show a committed move and its target portrait. Enemy
                letters identify the source of incoming threats. Shields halve
                harm until the recipient’s own opening. t counts own
                opportunities, not seconds. ∞ means permanent. ? means
                unresolved future choices. Charges release at the next own
                opportunity if uninterrupted. Threat figures assume intervening
                companions pass and current conditions persist, through existing
                commitments only. Unknown future choices stay unknown. A quarter
                mark means 25% less harm in its named protection scope.
              </p>
              <p>
                Press 1 to 4, then A to C for an enemy, or click a legal
                portrait plate. P passes. Space skips playback. Guide and Record
                pause playback.
              </p>
              {Object.entries(effectIntro).map(([name, text]) => (
                <p key={name}>
                  <StatusIcon status={name} />
                  <b>{name}:</b> {text}
                </p>
              ))}
            </div>
          ) : panel === "Record" ? (
            <ol className="max-h-[50dvh] overflow-y-auto">
              {session.record.map((r) => (
                <li key={r.id} className="border-t border-edge py-1">
                  Sector {r.room + 1}: {r.text}
                  {r.frame?.roll &&
                    ` Roll ${r.frame.roll.roll.toFixed(1)}/${
                      r.frame.roll.chance
                    }%: ${r.frame.roll.applied ? "landed" : "failed"}.`}
                </li>
              ))}
            </ol>
          ) : panel === "Menu" ? (
            <>
              <Button variant="secondary" onClick={() => setPanel("Restart")}>
                Restart
              </Button>
              <Button
                variant="secondary"
                disabled={run.phase !== "camp"}
                onClick={() => setPanel("Retreat")}
              >
                Retreat at camp
              </Button>
            </>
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
              <p>Leave the facility with the practice XP earned so far?</p>
              <Button
                onClick={() => {
                  setPanel(null);
                  const result = applyCommand(session, { kind: "retreat" });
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
                    <div className="h-12 w-16">
                      <Art u={u} />
                    </div>
                    {u.name}
                  </div>
                ))}
              </div>
              <p>
                Compare all four numbered results on the creatures. Choose a
                key, then a target. Enemies have already committed. Health
                carries between sectors; the station restores 10.
              </p>
              <Button onClick={() => setBriefing(false)}>Begin</Button>
            </>
          ) : teaching ? (
            <>
              <ul className="space-y-2">
                {newEffects.map((e) => (
                  <li key={e}>
                    <b>{e}:</b>{" "}
                    {effectIntro[e] ??
                      `${e} applies at the recipient’s own opportunities; its mark shows duration and chance.`}
                  </li>
                ))}
              </ul>
              <Button onClick={newIntro}>Understood</Button>
            </>
          ) : run.phase === "camp" ? (
            <>
              <div className="space-y-1">
                {run.team.map((u) => (
                  <div key={u.id} className="flex items-center gap-2">
                    <span className="flex-1">
                      {u.name}: {u.hp}/{u.max}
                    </span>
                    {u.hp <= 0 && run.revival > 0 && (
                      <Button
                        variant="secondary"
                        onClick={() => dispatch({ kind: "revive", id: u.id })}
                      >
                        Revive {u.name}
                      </Button>
                    )}
                  </div>
                ))}
              </div>
              {run.room === 1 && (
                <p>
                  The recovery station restores 10 health on the way into the
                  next sector.
                </p>
              )}
              <Button onClick={() => dispatch({ kind: "continue" })}>
                Continue
              </Button>
              <Button variant="secondary" onClick={() => setPanel("Retreat")}>
                Retreat
              </Button>
              <Button variant="secondary" onClick={() => setPanel("Record")}>
                Record
              </Button>
            </>
          ) : (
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
              <Button onClick={restart}>Play again</Button>
              <Button variant="secondary" onClick={() => setPanel("Record")}>
                Record
              </Button>
            </>
          )}
          {panel && (
            <Button variant="secondary" onClick={() => setPanel(null)}>
              Close
            </Button>
          )}
        </DialogContent>
      </Dialog>
    </main>
  );
}
