# Xalians platform direction

Started 2026-12-01. This is the top-level answer to "what is Xalians for, and what do we build next". It sits above the economy and generation design of record (`generation-economy-open-threads.md`, `xalian-generation-system.md`): those describe how the platform works once it runs; this decides what runs first and why. Each item below is marked **decided** (Nick's words, with date) or **open**.

## Context

Nick, 2026-12-01, after the Akinza sprite sheet was approved: the Luceras and Akinza creature work was partly an experiment to learn what can be built with Claude in 3D and animation, and he now has a good picture of it. On what he wants from Xalians, he described two appealing models. One is the Pokemon model, where he owns all the IP and makes all the games. The other is an open-source-like model, where creators join in using the lore and universe. He did not rule out a blend. His constraints, in his words: "I am not going to hire an engineering team. I'm not going to quit my job to work on this. So, it's a passion project or a pet project at this point." The goal is to keep iterating at pet-project pace until "there's a legitimate money-making avenue, or we have legitimate users that create the opportunity to make money".

Evidence behind the plan: the platform survey and direction comparison in `C:\dev\art-data\xalians-platform\` (survey.md, direction\options.md, both 2026-12-01). The Akinza retro (`docs/design/species-construction/akinza/retro-2026-12-01.md` on branch `akinza/construction-loop`) measured one high-fidelity creature at 66 days and about 475M Claude tokens.

## Decisions and proposals

| # | Item | Status | Source |
|---|---|---|---|
| 1 | Xalians is a pet project until a trigger (below) justifies more time; no team, no full-time work before then | decided | Nick, 2026-12-01 |
| 2 | **Powerworks is the first flagship game**: "the closest to a representation of how I would most obviously expect creators to use the different creature data points... the most representative of what the creatures are" | decided | Nick, 2026-12-01 |
| 3 | Blend: **own the canon, open the sandbox**. Nick owns the official world and games; fans and creators get a revocable fan content policy, with a separate approval path into official canon. A real open license (SRD or share-alike style) is a one-way door, opened only if creators actually show up | decided (Nick, 2026-12-01: "I agree with everything you're saying above"); matches Nick's 2026-10-15 creator direction (creators work within Xalia under clear guidelines, separate canon approval, established species first) | `xalian-generation-system.md` section 2; `creator-ecosystem-discussion-2026-10-15.md` |
| 4 | Pet-project rules: every round ships live and measurable; nothing that needs constant tending (live economy with real value, payments, multiplayer servers, moderation) before a trigger; one game at a time; the economy design stays on paper until there are players to balance it for | decided (Nick, 2026-12-01, same answer) | this doc |
| 5 | Creature art and animation run as Nick's separate art stream, not inside game or platform work. Game UX is designed as if that pipeline supplies whatever art, sizes and animations a layout needs: a game defines its art slots and uses current art as placeholders, and its own passes spend effort on every other part of the UX and UI. (On 2026-12-01 this read "high-fidelity art parked, cheaper consistent style"; Nick clarified on 2026-12-02 that it was an interim stop on art iteration, not a constraint on games.) | decided (Nick, 2026-12-01; clarified 2026-12-02: "Assume that there's a separate pipeline building all the animations we need, and you should be focusing on all of the other user experience and UI aspects") | Akinza retro |
| 6 | Trigger ladder (below), with the thresholds still to be set by Nick | decided (Nick, 2026-12-01, same answer); thresholds open | this doc |

## Stages

1. **Measure and consolidate (days).** The site has no visitor analytics at all, so no trigger could be seen. Add privacy-friendly counting of visits, return visits, plays and finishes (Nick, 2026-12-01: start on telemetry). The service is PostHog's free tier in its own organization, with no cookies, no session recordings and no personal data. Bring `main` back to the whole story: decide per branch to merge, keep or retire the unmerged work (about 145 branches, including the Akinza and Luceras pipelines).
2. **Finish Powerworks as a free game a stranger enjoys in ten minutes**, built on generated creatures. It needs no accounts or economy; it lives on the site and on a web-game portal.
3. **Open the sandbox cheaply.** A plain-language fan content policy, the lore already published (the encyclopedia and the machine-readable Codex at `/llms.txt`), and one gathering place. Then watch for unprompted creation.
4. **Follow the signal.** Returning players lead to the Pokemon branch: more games, accounts, the economy, something to sell. Creators showing up lead to the open branch: a creator kit, a real license, a canon path. If neither shows, try a different hook. That costs weeks, not months.

## Trigger ladder

| Rung | What it looks like (thresholds open) | What it unlocks |
|---|---|---|
| 1. People come back | A few hundred visitors a month with a real share returning; game players returning within a week | More pet-project time on the game; accounts to save progress |
| 2. People make things | Unprompted fan art, posts or ideas; someone asks to build in Xalia | Fan policy and gathering place, then a creator kit |
| 3. People pay without being pushed | Supporters or sales covering hosting and tools for three months running | The economy, a store or a paid game becomes worth building |
| 4. The vault | Income growing for about six months toward a monthly figure Nick names, or a concrete partner or publisher | Semi-full-time work is on the table |

Whichever of rungs 1 and 2 fires first indicates which model to lean into.

## Parked until a trigger

The other three creature games (Reclamation, Expedition or Long Return, Duel) are preserved, not deleted. Also parked here: the economy implementation. Creature art (three-quarter sprites, the live 3D model, the shared studio light #820) continues in Nick's separate art stream, outside this plan.
