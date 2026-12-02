import {
  blendCommand,
  createBlendRun,
  type BlendRun,
  type BlendCommand,
  type BlendFrame,
  type BlendPace,
  isBlendPace,
} from "@xalians/rules/dungeon/blend";
import { displayHP, frameWords, recoveryAmounts } from "./view";

export const SAVE_KEY = "xalians.powerworks.blend.v1";
const VERSION = 1;
const RULES = "blend-pass5-2026-12-01";
export type RecordBeat = {
  id: string;
  room: number;
  text: string;
  frame?: BlendFrame;
};
export type Session = {
  seed: number;
  commands: BlendCommand[];
  run: BlendRun;
  record: RecordBeat[];
  seen: string[];
};
export const freshSession = (seed = 1, pace: BlendPace = "standard"): Session => ({
  seed,
  commands: [],
  run: createBlendRun(seed, { pace }),
  record: [],
  seen: [],
});
export function applyCommand(
  session: Session,
  command: BlendCommand
): { session: Session; frames: BlendFrame[] } {
  const result = blendCommand(session.run, command, true);
  const transaction = session.commands.length;
  const recovered =
    command.kind === "continue" ? recoveryAmounts(session.run) : [];
  const beats: RecordBeat[] = result.frames.length
    ? result.frames.map((frame, i) => ({
        id: `${transaction}:${i}`,
        room: session.run.room,
        text: frameWords(i > 0 ? result.frames[i - 1] : session.run, frame),
        frame,
      }))
    : [
        {
          id: `${transaction}:command`,
          room: session.run.room,
          text:
            command.kind === "act"
              ? "Passed."
              : command.kind === "continue"
              ? `Entered sector ${result.state.room + 1}.`
              : command.kind === "retreat"
              ? "Retreated from the facility."
              : "id" in command
              ? `Revived ${command.id}.`
              : "Camp action.",
        },
      ];
  return {
    session: {
      ...session,
      commands: [...session.commands, structuredClone(command)],
      run: result.state,
      record: [
        ...session.record,
        ...(recovered.length
          ? [
              {
                id: `${transaction}:recovery`,
                room: session.run.room,
                text: `Recovery station: ${recovered
                  .map(
                    (r) => `${r.name} +${displayHP(r.amount)} (${displayHP(r.before)} → ${displayHP(r.after)})`
                  )
                  .join("; ")}.`,
              },
            ]
          : []),
        ...beats,
      ],
    },
    frames: result.frames,
  };
}
export const encode = (value: unknown) =>
  JSON.stringify(value, (_k, v) =>
    typeof v === "number" && !Number.isFinite(v)
      ? { $number: String(v) }
      : v instanceof Map
      ? { $map: [...v] }
      : v instanceof Set
      ? { $set: [...v] }
      : v
  );
export function saveSession(session: Session) {
  return JSON.stringify({
    version: VERSION,
    rules: RULES,
    seed: session.seed,
    pace: session.run.pace ?? "standard",
    commands: session.commands,
    seen: session.seen,
    fingerprint: encode(session.run),
  });
}
/** Commands are the authority. A cache never casts untrusted JSON to a live run. */
export function restoreSession(raw: string): Session {
  const data = JSON.parse(raw);
  if (
    data.version !== VERSION ||
    data.rules !== RULES ||
    !Number.isInteger(data.seed) ||
    (data.pace !== undefined && !isBlendPace(data.pace)) ||
    !Array.isArray(data.commands) ||
    data.commands.length > 2000
  )
    throw new Error("Incompatible blend save.");
  let session = freshSession(data.seed, data.pace ?? "standard");
  for (const c of data.commands) {
    if (!c || !["act", "continue", "revive", "retreat"].includes(c.kind))
      throw new Error("Invalid saved command.");
    if (
      c.kind === "act" &&
      (!Number.isInteger(c.opportunity) ||
        (c.order !== null &&
          (!c.order ||
            !Number.isInteger(c.order.move) ||
            typeof c.order.target !== "string")))
    )
      throw new Error("Invalid saved act.");
    if (c.kind === "revive" && typeof c.id !== "string")
      throw new Error("Invalid saved revive.");
    session = applyCommand(session, c).session;
  }
  if (encode(session.run) !== data.fingerprint)
    throw new Error(
      "Saved replay differs from current blend rules or content."
    );
  session.seen = Array.isArray(data.seen)
    ? data.seen.filter((x: unknown): x is string => typeof x === "string")
    : [];
  return session;
}
/** Claim first, then commit. Repeated completion callbacks have no pending transaction. */
export function claim<T>(pending: { current: T | null }): T | null {
  const value = pending.current;
  pending.current = null;
  return value;
}
