/** Shared facility/creature cues. No game state, DOM, assets, or playback timers. */
export type SoundEvent =
  | { kind: "hit"; size?: number; strong?: boolean }
  | { kind: "weakHit" | "heal" | "guard" | "statusApplied" | "statusResisted"
      | "chargeStart" | "chargeRelease" | "chargeBroken" | "knockout"
      | "yourTurn" | "intentChanged" | "sectorCleared" | "victory" | "defeat" | "tap" };

export const SOUND_KINDS: SoundEvent["kind"][] = [
  "hit", "weakHit", "heal", "guard", "statusApplied", "statusResisted",
  "chargeStart", "chargeRelease", "chargeBroken", "knockout", "yourTurn",
  "intentChanged", "sectorCleared", "victory", "defeat", "tap",
];
export const SOUND_STORAGE_KEY = "xalians.powerworks.muted.v1";
export const MASTER_GAIN = 0.22;

type Tone = [frequency: number, end: number, duration: number, delay: number, level: number, wave?: OscillatorType];

function tones(event: SoundEvent): Tone[] {
  switch (event.kind) {
    // Classic's triangle impact, falling pitch and soft exponential tail form the core.
    case "hit": {
      const size = Math.max(0, Math.min(1, Number.isFinite(event.size) ? event.size! : 0.5));
      const pitch = 190 - size * 70;
      return [[pitch, 45, 0.16 + size * 0.08, 0, 0.38, "triangle"],
        [event.strong ? 72 : 310, event.strong ? 34 : 130, event.strong ? 0.3 : 0.07, 0, event.strong ? 0.3 : 0.1]];
    }
    case "weakHit": return [[210, 85, 0.09, 0, 0.2, "triangle"], [780, 310, 0.035, 0, 0.08, "square"]];
    case "heal": return [[330, 480, 0.18, 0, 0.2], [495, 660, 0.22, 0.09, 0.17]];
    case "guard": return [[180, 240, 0.22, 0, 0.22, "triangle"], [540, 530, 0.28, 0.015, 0.12]];
    case "statusApplied": return [[400, 520, 0.11, 0, 0.17, "triangle"], [640, 760, 0.12, 0.07, 0.13]];
    case "statusResisted": return [[260, 220, 0.065, 0, 0.16, "triangle"], [260, 170, 0.08, 0.09, 0.13, "triangle"]];
    case "chargeStart": return [[95, 380, 0.45, 0, 0.2, "triangle"], [190, 570, 0.4, 0.035, 0.09]];
    case "chargeRelease": return [[480, 65, 0.25, 0, 0.3, "triangle"], [90, 32, 0.36, 0, 0.27]];
    case "chargeBroken": return [[320, 40, 0.23, 0, 0.22, "sawtooth"], [115, 35, 0.16, 0.06, 0.16, "triangle"]];
    case "knockout": return [[140, 35, 0.4, 0, 0.28, "triangle"], [280, 48, 0.32, 0.07, 0.12]];
    case "yourTurn": return [[392, 392, 0.11, 0, 0.15], [588, 588, 0.17, 0.1, 0.16]];
    case "intentChanged": return [[680, 620, 0.055, 0, 0.11, "triangle"], [460, 420, 0.08, 0.065, 0.11, "triangle"]];
    case "sectorCleared": return [[220, 220, 0.18, 0, 0.2, "triangle"], [330, 330, 0.2, 0.13, 0.18], [440, 440, 0.25, 0.26, 0.16]];
    case "victory": return [[220, 220, 0.24, 0, 0.18, "triangle"], [330, 330, 0.24, 0.14, 0.18], [440, 440, 0.27, 0.28, 0.17], [660, 660, 0.36, 0.42, 0.14]];
    case "defeat": return [[220, 196, 0.24, 0, 0.18, "triangle"], [165, 147, 0.26, 0.2, 0.17], [110, 55, 0.36, 0.4, 0.19]];
    case "tap": return [[520, 260, 0.035, 0, 0.1, "triangle"]];
  }
}

/** Also accepts OfflineAudioContext, so exported samples use the actual runtime synth. */
export function synthesizeSound(audio: BaseAudioContext, destination: AudioNode, event: SoundEvent, onDone?: () => void) {
  const voices: OscillatorNode[] = [];
  let remaining = tones(event).length;
  for (const [frequency, end, duration, delay, level, wave = "sine"] of tones(event)) {
    const oscillator = audio.createOscillator();
    const envelope = audio.createGain();
    const start = audio.currentTime + delay;
    oscillator.type = wave;
    oscillator.frequency.setValueAtTime(frequency, start);
    oscillator.frequency.exponentialRampToValueAtTime(end, start + duration);
    envelope.gain.setValueAtTime(0, start);
    envelope.gain.linearRampToValueAtTime(level, start + 0.004);
    envelope.gain.exponentialRampToValueAtTime(0.0001, start + duration);
    oscillator.connect(envelope).connect(destination);
    oscillator.onended = () => { oscillator.disconnect(); envelope.disconnect(); if (--remaining === 0) onDone?.(); };
    voices.push(oscillator);
    oscillator.start(start);
    oscillator.stop(start + duration + 0.015);
  }
  return () => { for (const voice of voices) { try { voice.stop(); } catch { /* Ended already. */ } } };
}

type StorageAccess = Pick<Storage, "getItem" | "setItem">;
type Options = { context?: () => AudioContext | null; storage?: () => StorageAccess };
export function createPowerworksSound(options: Options = {}) {
  const storage = options.storage ?? (() => localStorage);
  let muted = false;
  try { muted = storage().getItem(SOUND_STORAGE_KEY) === "true"; } catch { /* Visit-only preference. */ }
  let gestured = false;
  let audio: AudioContext | null = null;
  let master: GainNode | null = null;
  const playing = new Set<() => void>();
  const stop = () => { for (const cancel of playing) cancel(); playing.clear(); };
  const resume = () => {
    try { void audio?.resume().catch(() => {}); } catch { /* Audio is optional. */ }
  };
  return {
    get muted() { return muted; },
    /** Call directly from a click or keyboard activation, never from an effect. */
    unlock() {
      gestured = true;
      try {
        if (!audio) {
          const Constructor = globalThis.AudioContext ?? (globalThis as typeof globalThis & { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
          audio = options.context ? options.context() : Constructor ? new Constructor() : null;
          if (audio) {
            master = audio.createGain();
            master.gain.value = muted ? 0 : MASTER_GAIN;
            master.connect(audio.destination);
          }
        }
        resume();
      } catch { audio = null; master = null; }
    },
    setMuted(value: boolean) {
      muted = value;
      if (value) stop();
      try { storage().setItem(SOUND_STORAGE_KEY, String(value)); } catch { /* Visit-only preference. */ }
      try { if (master && audio) master.gain.setValueAtTime(value ? 0 : MASTER_GAIN, audio.currentTime); } catch { /* Audio is optional. */ }
    },
    play(event: SoundEvent) {
      if (!gestured || muted || !audio || !master || audio.state === "closed") return;
      try {
        const cancel = synthesizeSound(audio, master, event, () => playing.delete(cancel));
        playing.add(cancel);
      } catch { /* Unsupported audio never interrupts play. */ }
    },
    stop,
    dispose() {
      stop();
      const closing = audio;
      audio = null;
      master = null;
      gestured = false;
      try { void closing?.close().catch(() => {}); } catch { /* Already closed or unsupported. */ }
    },
  };
}
