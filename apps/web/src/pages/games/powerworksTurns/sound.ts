import type { SoundEvent } from "@/lib/sfx/powerworksSound";
import type { Beat } from "./view";
import type { BeatPhase } from "./playback";

/** Translate only events turn mode actually emits. The shared sound module also serves the blend. */
export function beatSounds(beats: Beat[], phase: BeatPhase = "impact"): SoundEvent[] {
  return beats.flatMap((beat): SoundEvent[] => {
    const e = beat.event;
    if (phase === "approach") return e.kind === "redirect" ? [{ kind: "intentChanged" }] : [];
    if (phase === "settle") return e.kind === "hit" && e.fell ? [{ kind: "knockout" }] : [];
    if (phase !== "impact") return [];
    switch (e.kind) {
      case "hit": return [
        e.amount === 0 || e.step < 1 || !!beat.weakened
          ? { kind: "weakHit" }
          : { kind: "hit", size: Math.min(1, e.amount / 60), strong: e.step > 1 },
      ];
      case "heal": return [{ kind: e.amount > 0 ? "heal" : "statusResisted" }];
      case "shield": return [{ kind: e.amount > 0 ? "guard" : "statusResisted" }];
      case "boost": case "hinder": case "delay": return [{ kind: e.amount > 0 ? "statusApplied" : "statusResisted" }];
      case "lapsed": return [{ kind: "statusResisted" }];
      case "redirect": return [];
      case "pass": return [];
    }
  });
}
