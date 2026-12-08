// Tier: immersive. Development-only isolated legend packet and labeled review board.
import React from "react";
import { ConsequenceMark, markCandidates, selectedMarks, type MarkEffect } from "../../src/pages/games/powerworksBlend/resultMarks";
import { ResultIcon } from "../../src/pages/games/powerworksBlend/resultArt";
const effectNames: Record<MarkEffect, string> = {
  weaken: "Weaken", bind: "Bind", slow: "Slow", stun: "Stun",
  corrosion: "Corrode", broken: "Stop the rush", charged: "Charge stays",
};
export function MarkSheet() {
  const blind = new URLSearchParams(location.search).get("blind") === "1";
  if (new URLSearchParams(location.search).get("before") === "1") return <main data-tier="immersive" className="grid w-max grid-cols-3 gap-6 bg-glass p-6 text-ink">
    <span className="text-small">Effect</span><span className="text-small">Round 2</span><span className="text-small">Round 3</span>
    {(Object.keys(markCandidates) as MarkEffect[]).map(effect => <React.Fragment key={effect}>
      <span className="flex w-40 items-center text-small">{effectNames[effect]}</span>
      <span className="flex h-24 w-40 items-center justify-center gap-6"><ResultIcon kind={effect} size={64} /><ResultIcon kind={effect} size={20} /></span>
      <span className="flex h-24 w-40 items-center justify-center gap-6"><ConsequenceMark effect={effect} size={64} /><ConsequenceMark effect={effect} size={20} /></span>
    </React.Fragment>)}
  </main>;
  return <main data-tier="immersive" className={`grid w-max gap-4 bg-glass p-6 text-ink ${blind ? "grid-cols-3" : "grid-cols-4"}`}>
    {(Object.keys(markCandidates) as MarkEffect[]).flatMap((effect, ei) => [...markCandidates[effect].map((mark, ci) =>
      <figure key={`${effect}-${ci}`} data-mark={effect === "weaken" && ci === 3 ? 22 : ei * 3 + ci + 1} className="m-0 flex w-56 flex-col items-center gap-3 border border-edge-strong p-4">
        <span className="font-data text-small">{blind ? (effect === "weaken" && ci === 3 ? 22 : ei * 3 + ci + 1) : `${effectNames[effect]} / ${ci + 1}`}</span>
        <span className="flex h-14 items-center gap-6"><ConsequenceMark effect={effect} candidate={ci} size={48} /><ConsequenceMark effect={effect} candidate={ci} size={20} /></span>
        {!blind && <><span className="text-small">{mark.name}</span><span data-mark-score className="text-small">Pending legend score{selectedMarks[effect] === ci ? " / selected" : ""}</span></>}
      </figure>
    ), ...(!blind && markCandidates[effect].length < 4 ? [<span key={`${effect}-space`} />] : [])])}
  </main>;
}
