// Development-only boards for the portrait status study. Labels sit outside every cell.
import React from "react";
import type { Unit } from "@xalians/rules/dungeon";
import { arenaSession } from "./arena";
import { portraitEffects, treatments, selectedTreatments, StatusPortrait, type PortraitEffect } from "../../src/pages/games/powerworksBlend/statusPortrait";
import { Knockout } from "../../src/pages/games/powerworksBlend/resultArt";

function Phone({ children, id }: { children: React.ReactNode; id: string }) {
  return <div data-phone={id} className="flex size-16 shrink-0 items-center justify-center overflow-hidden bg-glass">{children}</div>;
}
const isCharge = (e: PortraitEffect) => e === "broken" || e === "charged";
export function PortraitBoard() {
  const enemies = arenaSession("four").run.enemies, guardian = arenaSession("one").run.enemies[0];
  const [crawler, drone, shield, discharge] = enemies;
  const unitsFor = (e: PortraitEffect): Unit[] => isCharge(e) ? [discharge, guardian] : [crawler, drone];
  const chance = new URLSearchParams(location.search).get("chance");
  if (chance) return <main data-tier="immersive" className="w-max bg-glass p-6 text-ink"><div className="flex gap-8">
    {[40, 75].flatMap(n => [false, true].map(partial => <div key={`${n}-${partial}`} data-chance={`${n}-${partial}`} className="flex min-h-24 w-24 items-center justify-center bg-glass">
      <StatusPortrait unit={crawler} effect="bind" size={64} chance={n} word="" strength={partial ? n : undefined} />
    </div>))}
  </div></main>;
  return <main data-tier="immersive" className="w-max bg-room p-6 text-ink">
    {portraitEffects.map(effect => <section key={effect} data-effect-board={effect} className="mb-6 bg-room">
      <h2 className="mb-3 font-legend text-heading">{effect}</h2>
      <div className="flex gap-6">
        {treatments[effect].map((title, candidate) => <figure key={title} data-candidate={`${effect}-${candidate}`} className="m-0 border-b border-edge-strong pb-4">
          <figcaption className="mb-2 text-small">{candidate + 1}. {title}</figcaption>
          <div className="flex items-end gap-3">
            <div className="flex flex-col gap-2">{unitsFor(effect).map(u => <Phone key={u.id} id={`${effect}-${candidate}-${u.species}`}>
              <StatusPortrait unit={u} effect={effect} candidate={candidate} size={64} word="" /></Phone>)}</div>
            {unitsFor(effect).map(u => <div key={u.id} data-large={u.species} className="overflow-hidden bg-glass">
              <StatusPortrait unit={u} effect={effect} candidate={candidate} size={168} word="" /></div>)}
          </div>
        </figure>)}
      </div>
    </section>)}
    <section data-effect-board="roster" className="mb-6 bg-room">
      <h2 className="mb-3 font-legend text-heading">Current pick on every enemy</h2>
      <div className="flex flex-col gap-2">
        {portraitEffects.map(effect => <div key={effect} className="flex items-center gap-3"><span className="w-24 text-small">{effect}</span>
          {(isCharge(effect) ? [discharge, guardian] : [crawler, drone, shield, discharge, guardian]).map(u => <React.Fragment key={u.id}>
            <Phone id={`roster-${effect}-${u.species}`}><StatusPortrait unit={u} effect={effect} size={64} word="" /></Phone>
            <div className="overflow-hidden bg-glass"><StatusPortrait unit={u} effect={effect} candidate={selectedTreatments[effect]} size={128} word="" /></div>
          </React.Fragment>)}
        </div>)}
      </div>
    </section>
    <section data-effect-board="stun-knockout" className="bg-room">
      <h2 className="mb-3 font-legend text-heading">Stun beside knockout, phone size</h2>
      <div className="flex gap-6">
        {[crawler, drone, shield, discharge].map(u => <div key={u.id} className="flex gap-2">
          {[0, 1, 2].map(c => <Phone key={c} id={`pair-stun-${c}-${u.species}`}><StatusPortrait unit={u} effect="stun" candidate={c} size={64} word="" /></Phone>)}
          <Phone id={`pair-ko-${u.species}`}><Knockout unit={u} /></Phone>
        </div>)}
      </div>
    </section>
  </main>;
}
