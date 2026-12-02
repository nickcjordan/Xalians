import { isBlendPace, type BlendPace } from "@xalians/rules/dungeon/blend";
export const PACE_KEY = "xalians.powerworks.blend.pace";
export function savePace(pace: BlendPace) {
  try { localStorage.setItem(PACE_KEY, pace); } catch { /* The choice still works for this visit. */ }
}
export function readPace(): BlendPace {
  const url = new URLSearchParams(location.search).get("pace");
  if (isBlendPace(url)) { savePace(url); return url; }
  try {
    const saved = localStorage.getItem(PACE_KEY);
    if (isBlendPace(saved)) return saved;
  } catch { /* Standard is available without browser storage. */ }
  return "standard";
}
