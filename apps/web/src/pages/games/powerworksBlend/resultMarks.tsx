// Tier: immersive. Original consequence drawings for the opt-in third cell study.
import React from "react";

export const markCandidates = {
  weaken: [
    { name: "Attack shrinks", path: "M2 4h8V1l5 7-5 7v-3H2zM18 16h3v-2l2 4-2 4v-2h-3M15 15l-3 7" },
    { name: "Blade cut in half", path: "M3 3l9 3-4 4zM12 10l9 6-4 4-5-7M3 21l6-6M3 16l5 5M3 12l18-3" },
    { name: "Half strength strike", path: "M2 6h6V2l5 8-5 8v-4H2zM17 4v15M14 16l3 3 3-3M21 7v3" },
    { name: "Sword at half harm", path: "M5 2 2 6v8l3 3 3-3V6zM1 17h8M5 17v5M15 3l2-1v6M13 13l9-4M15 17c0-4 7-4 6 0l-6 5h7" },
  ],
  bind: [
    { name: "Closing hits barrier", path: "M2 12h11M9 7l5 5-5 5M18 3v18M22 3v18M18 5h4M18 12h4M18 19h4" },
    { name: "Ankle tether", path: "M7 2v11l-4 4v3h11v-4l-3-3V2M11 11h7a3 3 0 0 1 0 6h-3M21 9v12M18 21h6" },
    { name: "Footsteps barred", path: "M3 6c-3 2-2 7 0 7s4-5 2-7zM9 14c-3 2-2 7 0 7s4-5 2-7zM14 12h6M17 9l3 3-3 3M22 3v18" },
  ],
  slow: [
    { name: "Turn moves back", path: "M2 5h5v5H2zM10 5h5v5h-5zM18 5h5v5h-5zM4 14v5h16M16 15l4 4-4 4" },
    { name: "Delayed clock", path: "M6 5a8 8 0 1 1-2 12M12 7v6l4 2M1 3l5 2-3 5M1 14h5M2 18h3" },
    { name: "Time drags", path: "M8 2h14M8 22h14M9 2v5l10 10v5M21 2v5L11 17v5M1 9h5M2 14h4M3 19h3" },
  ],
  stun: [
    { name: "Turn crossed out", path: "M2 5h5v5H2zM10 5h5v5h-5zM18 5h5v5h-5zM9 2l7 11M16 2 9 13M5 17h14M15 13l4 4-4 4" },
    { name: "Dazed head", path: "M5 22v-5a7 7 0 0 1 14 0v5M8 17l3 3M11 17l-3 3M14 17l3 3M17 17l-3 3M11 2l2 3 4-1-2 3 1 3-4-1-3 1 1-3-3-2z" },
    { name: "Turn cannot complete", path: "M5 8a8 8 0 1 1-1 8M1 8h5V3M8 8l9 9M17 8l-9 9" },
  ],
  corrosion: [
    { name: "Drop eats plate", path: "M7 1C1 7 4 10 7 10s6-3 0-9M15 3c-3 3-2 5 0 5s3-2 0-5M2 14h8l2 4 4-3 2 6h4M2 14v8h20M6 18h1" },
    { name: "Pitted shield", path: "M12 2l9 4v7l-4-1 1 5-5-1-1 6-9-8V6zM8 9h1M7 13h1M13 7h1" },
    { name: "Metal crumbles", path: "M2 6h20v6l-4-1 1 5-6-2-2 5-9-3zM17 20l3-2 2 4zM6 21h2M12 3l2-2" },
  ],
  broken: [
    { name: "Rush meets wall", path: "M1 4l6 6H3v4h4l-6 6M9 4l7 8-7 8M20 2v20M17 5h6M17 19h6" },
    { name: "Broken rush arrow", path: "M1 9h7l-2 6H1M12 9h3V4l8 8-8 8v-5h-5M7 4l5 16" },
    { name: "Canceled charge", path: "M4 17a9 9 0 1 1 16 0M3 12l1 5 5-1M14 2l-5 10h5l-3 9M2 2l20 20" },
  ],
  charged: [
    { name: "Charge continues", path: "M3 16a9 9 0 1 1 18 0M17 13l4 3 2-5M13 3l-5 9h5l-2 9" },
    { name: "Stored charge retained", path: "M3 7h16v14H3zM7 7V3h8v4M12 9l-4 6h4l-1 4M17 3l2 2 4-4" },
    { name: "Windup carries on", path: "M2 7h15M13 3l4 4-4 4M6 11l-4 5h6l-4 6M12 17h10M18 13l4 4-4 4" },
  ],
} as const;
export type MarkEffect = keyof typeof markCandidates;

// Final selections and fallback words are filled from the isolated reader test.
export const selectedMarks: Record<MarkEffect, number> = {
  weaken: 3, bind: 0, slow: 0, stun: 1, corrosion: 0, broken: 0, charged: 1,
};
export const markWords: Record<MarkEffect, string> = {
  weaken: "Weaken", bind: "Bind", slow: "Slow", stun: "Stun",
  corrosion: "Corrode", broken: "Stop", charged: "Stays",
};
export function ConsequenceMark({ effect, candidate = selectedMarks[effect], size = 20, chance }: {
  effect: MarkEffect; candidate?: number; size?: number; chance?: number;
}) {
  return <svg aria-hidden data-consequence-mark={effect} viewBox="0 0 24 24"
    style={{ width: size, height: size }} className="shrink-0 overflow-visible text-ink"
    fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    {chance !== undefined && <>
      <circle cx="12" cy="12" r="14" stroke="var(--color-edge-strong)" strokeWidth="2.5" />
      <circle cx="12" cy="12" r="14" transform="rotate(-90 12 12)" pathLength="100"
        strokeDasharray={`${chance} 100`} stroke="var(--color-caution)" strokeWidth="2.5" />
    </>}
    <path d={markCandidates[effect][candidate].path} />
  </svg>;
}
