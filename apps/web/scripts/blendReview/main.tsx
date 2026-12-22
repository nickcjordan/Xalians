// Development-only review entry, excluded from the production build input.
import React from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router";
import "../../src/styles/globals.css";
import PowerworksBlendPage from "../../src/pages/games/powerworksBlend/powerworksBlendPage";
import {
  freshSession,
  applyCommand,
} from "../../src/pages/games/powerworksBlend/session";
import { effectIntro } from "../../src/pages/games/powerworksBlend/view";
import { criticSectorOne } from "../../../../packages/rules/src/dungeon/fixtures/blend-critic";
import { greedyBlendPolicy } from "../../../../packages/rules/src/dungeon/blend";
import criticReplay from "./critic2-replay.json";
import criticMobileReplay from "./critic2-mobile-replay.json";
import criticSupplementReplay from "./critic2-supplement-replay.json";
import { critic3Session, type Critic3Case } from "./critic3";
import { arenaSession } from "./arena";
import { CellSheet } from "./cellSheet";
import { ArtBoard } from "./artBoard";
import { ArtSheet } from "./artSheet";
import { MarkSheet } from "./markSheet";
import { PortraitBoard } from "./portraitBoard";
const params = new URLSearchParams(location.search),
  mode = params.get("state") ?? "critic";
let session = freshSession(Number(params.get("seed") ?? 1));
const act = (move: number | null, target = "M1") => {
  session = applyCommand(session, {
    kind: "act",
    opportunity: session.run.active!.opportunity,
    order: move === null ? null : { move, target },
  }).session;
};
if (["critic2", "critic2-mobile", "critic2-supplement"].includes(mode)) {
  const replay =
    mode === "critic2"
      ? criticReplay
      : mode === "critic2-mobile"
      ? criticMobileReplay
      : criticSupplementReplay;
  session = freshSession(replay.seed);
  for (const command of replay.commands.slice(
    0,
    Number(params.get("step") ?? 0)
  ))
    session = applyCommand(
      session,
      command as Parameters<typeof applyCommand>[1]
    ).session;
}
if (mode === "critic") session.run = criticSectorOne();
if (mode === "tick") {
  session.run = criticSectorOne();
  const s = session.run,
    health: Record<string, number> = { Vo: 4, Ve: 13, H: 39, B: 45 };
  for (const u of s.team) u.hp = health[u.id];
  s.preparing = [];
  s.slots = s.slots.map((slot) => ({
    ...slot,
    due: s.time + (slot.actorId === "Vo" ? 0.01 : 5),
  }));
  for (const enemy of s.enemies)
    s.slots.push({ actorId: enemy.id, due: s.time + 10, interval: 6.25 });
}
if (["voltish", "zero", "hippochamp", "slow-result"].includes(mode)) {
  act(0);
  if (["hippochamp", "slow-result"].includes(mode)) act(2, "M2");
  if (mode === "slow-result") act(2, "M2");
}
const targetCamp = mode === "camp2" ? 1 : mode === "camp3" ? 2 : 0;
if (
  [
    "camp",
    "camp2",
    "camp3",
    "ending",
    "sector2",
    "sector2voltish",
    "sector3charge",
    "boss",
    "one-enemy",
  ].includes(mode)
) {
  let n = 0;
  while (session.run.phase === "planning" || session.run.phase === "camp") {
    const s = session.run;
    if (mode.startsWith("camp") && s.phase === "camp" && s.room === targetCamp)
      break;
    if (mode === "sector2" && s.room === 1 && s.phase === "planning") break;
    if (
      mode === "one-enemy" &&
      s.room === 0 &&
      s.phase === "planning" &&
      s.enemies.filter((u) => u.hp > 0).length === 1
    )
      break;
    if (mode === "sector2voltish" && s.room === 1 && s.active?.actorId === "Vo")
      break;
    if (
      mode === "sector3charge" &&
      s.room === 2 &&
      s.enemies.some((u) => u.charge !== null) &&
      s.phase === "planning"
    )
      break;
    if (mode === "boss" && s.room === 3 && s.phase === "planning") break;
    if (++n > 500) throw new Error("Review state did not terminate.");
    session = applyCommand(
      session,
      s.phase === "camp"
        ? { kind: "continue" }
        : {
            kind: "act",
            opportunity: s.active!.opportunity,
            order: greedyBlendPolicy(s),
          }
    ).session;
  }
}
if (mode !== "lesson") session.seen = Object.keys(effectIntro);
if (mode === "critic3")
  session = critic3Session(params.get("case") as Critic3Case);
if (mode === "arena") session = arenaSession(params.get("case") ?? "two");
createRoot(document.getElementById("root")!).render(
  mode === "portraits4" ? <PortraitBoard /> : mode === "marks3" ? <MarkSheet /> : ["boards", "icons"].includes(mode) ? (
    <ArtBoard />
  ) : mode === "artcells" ? (
    <ArtSheet />
  ) : mode === "cells" ? (
    <CellSheet />
  ) : (
    <MemoryRouter>
      <PowerworksBlendPage
        initialSession={mode === "fresh" ? undefined : session}
      />
    </MemoryRouter>
  )
);
