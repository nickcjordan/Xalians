import { fileCue, SOUND_ASSET_URLS } from "./powerworksSoundCatalog";

/** Shared facility/creature cues. The event API is independent of game state. */
export type SoundEvent =
  | { kind: "hit"; size?: number; strong?: boolean }
  | {
      kind:
        | "weakHit"
        | "heal"
        | "guard"
        | "statusApplied"
        | "statusResisted"
        | "chargeStart"
        | "chargeRelease"
        | "chargeBroken"
        | "knockout"
        | "yourTurn"
        | "intentChanged"
        | "runStart"
        | "bossArrives"
        | "sectorCleared"
        | "victory"
        | "defeat"
        | "tap";
    };
export const SOUND_KINDS: SoundEvent["kind"][] = [
  "hit",
  "weakHit",
  "heal",
  "guard",
  "statusApplied",
  "statusResisted",
  "chargeStart",
  "chargeRelease",
  "chargeBroken",
  "knockout",
  "yourTurn",
  "intentChanged",
  "runStart",
  "bossArrives",
  "sectorCleared",
  "victory",
  "defeat",
  "tap",
];
export const SOUND_STORAGE_KEY = "xalians.powerworks.muted.v1";
// Files and synth gains are calibrated at unity. Do not attenuate them a second time.
export const MASTER_GAIN = 1;
type SynthKind = "tap" | "yourTurn" | "intentChanged";
export const SYNTH_GAINS: Record<SynthKind, readonly [number, number]> = {
  tap: [1.45, 1.45],
  yourTurn: [0.938642, 0.938642],
  intentChanged: [1.237371, 1.223207],
};
export function resolveSound(event: SoundEvent, alternate = false) {
  if (
    event.kind === "tap" ||
    event.kind === "yourTurn" ||
    event.kind === "intentChanged"
  ) {
    return { type: "synth" as const, kind: event.kind, alternate };
  }
  if (event.kind === "hit") {
    const size = Number.isFinite(event.size)
      ? Math.max(0, Math.min(1, event.size!))
      : 0.5;
    const band = size < 1 / 3 ? "Small" : size < 2 / 3 ? "Medium" : "Large";
    return fileCue(`hit${band}${event.strong ? "Strong" : ""}`, alternate);
  }
  return fileCue(event.kind, alternate);
}

type Tone = [
  frequency: number,
  end: number,
  duration: number,
  delay: number,
  level: number,
  wave?: OscillatorType
];
function tones(kind: SynthKind, alternate: boolean): Tone[] {
  switch (kind) {
    case "tap":
      return [
        [
          alternate ? 650 : 600,
          alternate ? 400 : 350,
          0.12,
          0,
          0.5,
          "triangle",
        ],
      ];
    case "yourTurn":
      return [
        [alternate ? 440 : 392, alternate ? 440 : 392, 0.12, 0, 0.4],
        [alternate ? 660 : 588, alternate ? 660 : 588, 0.18, 0.12, 0.4],
      ];
    case "intentChanged":
      return [
        [
          alternate ? 740 : 680,
          alternate ? 680 : 620,
          0.07,
          0,
          0.5,
          "triangle",
        ],
        [
          alternate ? 500 : 460,
          alternate ? 460 : 420,
          0.1,
          0.08,
          0.5,
          "triangle",
        ],
      ];
  }
}

/** OfflineAudioContext uses this same calibrated runtime envelope for listening WAVs. */
export function synthesizeSound(
  audio: BaseAudioContext,
  destination: AudioNode,
  event: SoundEvent,
  onDone?: () => void,
  alternate = false
) {
  const cue = resolveSound(event, alternate);
  if (cue.type !== "synth")
    throw new Error("Library cues require a decoded audio buffer");
  const voices: OscillatorNode[] = [];
  const notes = tones(cue.kind, alternate);
  let remaining = notes.length;
  for (const [frequency, end, duration, delay, level, wave = "sine"] of notes) {
    const oscillator = audio.createOscillator(),
      envelope = audio.createGain();
    const start = audio.currentTime + delay,
      amplitude = level * SYNTH_GAINS[cue.kind][alternate ? 1 : 0];
    oscillator.type = wave;
    oscillator.frequency.setValueAtTime(frequency, start);
    oscillator.frequency.exponentialRampToValueAtTime(end, start + duration);
    envelope.gain.setValueAtTime(0, start);
    envelope.gain.linearRampToValueAtTime(amplitude, start + 0.004);
    envelope.gain.setValueAtTime(amplitude * 0.85, start + duration * 0.55);
    envelope.gain.exponentialRampToValueAtTime(0.0001, start + duration);
    oscillator.connect(envelope).connect(destination);
    oscillator.onended = () => {
      oscillator.disconnect();
      envelope.disconnect();
      if (--remaining === 0) onDone?.();
    };
    voices.push(oscillator);
    oscillator.start(start);
    oscillator.stop(start + duration + 0.015);
  }
  return () => {
    for (const voice of voices) {
      try {
        voice.stop();
      } catch {
        /* Ended already. */
      }
    }
  };
}

/** Preserve solo calibration and control grouped/reduced-motion cue summation. */
export function createSoundOutput(
  audio: BaseAudioContext,
  destination: AudioNode
) {
  const master = audio.createGain(),
    ceiling = audio.createWaveShaper();
  master.gain.value = MASTER_GAIN;
  const curve = new Float32Array(8193);
  for (let i = 0; i < curve.length; i++)
    curve[i] = Math.max(
      -0.65,
      Math.min(0.65, (i * 2) / (curve.length - 1) - 1)
    );
  ceiling.curve = curve;
  ceiling.oversample = "4x";
  master.connect(ceiling).connect(destination);
  return master;
}

type StorageAccess = Pick<Storage, "getItem" | "setItem">;
type Options = {
  context?: () => AudioContext | null;
  storage?: () => StorageAccess;
  fetch?: typeof fetch;
};
export function createPowerworksSound(options: Options = {}) {
  const storage = options.storage ?? (() => localStorage);
  let muted = false;
  try {
    muted = storage().getItem(SOUND_STORAGE_KEY) === "true";
  } catch {
    /* Visit-only preference. */
  }
  let gestured = false,
    generation = 0;
  let audio: AudioContext | null = null,
    master: GainNode | null = null;
  const playing = new Set<() => void>();
  const buffers = new Map<string, Promise<AudioBuffer | null>>();
  const alternates = new Map<string, boolean>();
  const stop = () => {
    generation++;
    for (const cancel of playing) cancel();
    playing.clear();
  };
  const load = (url: string) => {
    let pending = buffers.get(url);
    if (!pending && audio) {
      const owner = audio;
      pending = Promise.resolve().then(async () => {
        try {
          const response = await (options.fetch ?? fetch)(url);
          if (!response.ok) throw new Error("Audio unavailable");
          return await owner.decodeAudioData(await response.arrayBuffer());
        } catch {
          if (buffers.get(url) === pending) buffers.delete(url);
          return null;
        }
      });
      buffers.set(url, pending);
    }
    return pending ?? Promise.resolve(null);
  };
  return {
    get muted() {
      return muted;
    },
    /** Call directly from a click or keyboard activation, never from an effect. */
    unlock() {
      gestured = true;
      try {
        if (!audio) {
          const Constructor =
            globalThis.AudioContext ??
            (
              globalThis as typeof globalThis & {
                webkitAudioContext?: typeof AudioContext;
              }
            ).webkitAudioContext;
          audio = options.context
            ? options.context()
            : Constructor
            ? new Constructor()
            : null;
          if (audio) {
            master = createSoundOutput(audio, audio.destination);
            master.gain.value = muted ? 0 : MASTER_GAIN;
          }
        }
        try {
          void audio?.resume().catch(() => {});
        } catch {
          /* Audio is optional. */
        }
        // Nothing is fetched or decoded until this gesture. All URLs are build assets.
        if (audio && !muted) for (const url of SOUND_ASSET_URLS) void load(url);
      } catch {
        audio = null;
        master = null;
      }
    },
    setMuted(value: boolean) {
      muted = value;
      if (value) stop();
      try {
        storage().setItem(SOUND_STORAGE_KEY, String(value));
      } catch {
        /* Visit-only preference. */
      }
      try {
        if (master && audio)
          master.gain.setValueAtTime(
            value ? 0 : MASTER_GAIN,
            audio.currentTime
          );
      } catch {
        /* Audio is optional. */
      }
      if (!value && gestured && audio)
        for (const url of SOUND_ASSET_URLS) void load(url);
    },
    play(event: SoundEvent) {
      if (!gestured || muted || !audio || !master || audio.state === "closed")
        return;
      const first = resolveSound(event),
        key = first.type === "file" ? first.key : first.kind;
      const alternate = alternates.get(key) ?? false;
      alternates.set(key, !alternate);
      const cue = resolveSound(event, alternate);
      try {
        if (cue.type === "synth") {
          const cancel = synthesizeSound(
            audio,
            master,
            event,
            () => playing.delete(cancel),
            alternate
          );
          playing.add(cancel);
        } else {
          const owner = audio,
            output = master,
            ticket = generation,
            requestedAt = performance.now();
          void load(cue.url).then((buffer) => {
            // Never replay a canceled or stale impact after a slow request or decode.
            if (
              !buffer ||
              muted ||
              !gestured ||
              owner !== audio ||
              ticket !== generation ||
              owner.state === "closed" ||
              performance.now() - requestedAt > 250
            )
              return;
            try {
              const source = owner.createBufferSource();
              source.buffer = buffer;
              source.connect(output);
              const cancel = () => {
                try {
                  source.stop();
                } catch {
                  /* Ended already. */
                }
              };
              source.onended = () => {
                source.disconnect();
                playing.delete(cancel);
              };
              playing.add(cancel);
              source.start();
            } catch {
              /* Unsupported audio never interrupts play. */
            }
          });
        }
      } catch {
        /* Unsupported audio never interrupts play. */
      }
    },
    stop,
    dispose() {
      stop();
      const closing = audio;
      audio = null;
      master = null;
      gestured = false;
      buffers.clear();
      alternates.clear();
      try {
        void closing?.close().catch(() => {});
      } catch {
        /* Already closed or unsupported. */
      }
    },
  };
}
