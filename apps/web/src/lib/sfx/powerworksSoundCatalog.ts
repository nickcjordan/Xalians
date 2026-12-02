// Build-owned URLs only. no-inline keeps audio out of the route JavaScript.
const urls = import.meta.glob<string>("./assets/*.mp3", {
  eager: true,
  query: "?url&no-inline",
  import: "default",
});
export const FILE_CUES = {
  hitSmall: ["hitSmall-primary.mp3", "hitSmall-alternate.mp3"],
  hitMedium: ["hitMedium-primary.mp3", "hitMedium-alternate.mp3"],
  hitLarge: ["hitLarge-primary.mp3", "hitLarge-alternate.mp3"],
  hitSmallStrong: [
    "hitSmallStrong-primary.mp3",
    "hitSmallStrong-alternate.mp3",
  ],
  hitMediumStrong: [
    "hitMediumStrong-primary.mp3",
    "hitMediumStrong-alternate.mp3",
  ],
  hitLargeStrong: [
    "hitLargeStrong-primary.mp3",
    "hitLargeStrong-alternate.mp3",
  ],
  weakHit: ["weakHit-primary.mp3", "weakHit-alternate.mp3"],
  heal: ["heal-primary.mp3", "heal-alternate.mp3"],
  guard: ["guard-primary.mp3", "guard-alternate.mp3"],
  statusApplied: ["statusApplied-primary.mp3", "statusApplied-alternate.mp3"],
  statusResisted: [
    "statusResisted-primary.mp3",
    "statusResisted-alternate.mp3",
  ],
  chargeStart: ["chargeStart-primary.mp3", "chargeStart-alternate.mp3"],
  chargeRelease: ["chargeRelease-primary.mp3", "chargeRelease-alternate.mp3"],
  chargeBroken: ["chargeBroken-primary.mp3", "chargeBroken-alternate.mp3"],
  knockout: ["knockout-primary.mp3", "knockout-alternate.mp3"],
  runStart: ["runStart-primary.mp3", "runStart-alternate.mp3"],
  bossArrives: ["bossArrives-primary.mp3", "bossArrives-alternate.mp3"],
  sectorCleared: ["sectorCleared-primary.mp3", "sectorCleared-alternate.mp3"],
  victory: ["victory-primary.mp3", "victory-alternate.mp3"],
  defeat: ["defeat-primary.mp3", "defeat-alternate.mp3"],
} as const;
export type FileCueKey = keyof typeof FILE_CUES;
export function fileCue(key: FileCueKey, alternate: boolean) {
  const asset = FILE_CUES[key][alternate ? 1 : 0];
  return { type: "file" as const, key, asset, url: urls["./assets/" + asset] };
}
export const SOUND_ASSET_URLS = Object.values(FILE_CUES).flatMap((pair) =>
  pair.map((asset) => urls["./assets/" + asset])
);
