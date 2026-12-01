# Site analytics

Implemented December 1, 2026 for the platform direction's visits, return visits, plays and finishes measurement stage. This adds observation only. Game rules, saves, receipts and rewards keep their existing behavior.

## Configuration and consent

`apps/web/src/config/analytics.ts` is the single configuration source. An empty `POSTHOG_KEY` disables every call and prevents SDK loading. The brief initially requested an empty key. Its orchestrator gate response explicitly supplied the public ingestion key and instructed this implementation to include it, so the committed configuration is enabled for eligible production visitors. It is not a secret or a project administration credential.

The module stays off in development, tests, localhost and loopback browsers, when Global Privacy Control or Do Not Track is on, when localStorage cannot be safely written, or after opt-out. The SDK loads dynamically after a rendered frame. Era validation loads the encyclopedia's bundled chronicle lazily and accepts its actual era keys.

`/privacy` explains counting and has an immediately effective, keyboard-operable localStorage opt-out. Browser privacy signals take priority over an opt-in choice. Failed preference writes disable analytics in memory for the visit and announce that the choice could not be saved. Other tabs receive preference changes through storage events. Pending captures and HTTP requests stop on opt-out; failed old requests cannot become valid after a later opt-in.

## Fixed privacy settings

- `persistence: 'localStorage'`, no analytics cookies, an anonymous browser ID, and anonymous session IDs.
- `autocapture: false`, `capture_pageview: false`, `capture_pageleave: false`.
- Session recording, surveys, heatmaps, performance capture, exception capture, dead clicks, rage clicks, remote flags/configuration and external SDK extensions are disabled.
- `person_profiles: 'never'`, no identification calls, IP-based enrichment disabled.
- Referrer and campaign persistence disabled. The outgoing traffic source is a hostname only. Full URLs, query strings, fragments and SDK initial-referrer properties are dropped.
- Requests use fetch with omitted credentials, no HTTP referrer, no beacon fallback, and a consent-bound abort signal. Batching is disabled. An old signal stays aborted after consent is restored.
- Every event is rebuilt from a strict schema. Extra properties are discarded, including account/user IDs, email, names, Cognito data, typed text, creature IDs and seeds. Enum checks also reject personal text disguised as a valid property.

The narrow SDK fetch-options extension uses the standard native AbortSignal. The real-SDK transport regression test covers this behavior as well as outgoing payloads and cookie writes.

## Event contract

| Event | Properties |
|---|---|
| `$pageview` | `path`: published route template, with dynamic segments replaced by `:id`; unknown routes become `/:unknown` |
| `powerworks_run_started` | `mode`: `turn` or `classic` |
| `powerworks_encounter_finished` | `index`: one-based encounter number; `result`: `victory`, `defeat` or `retreat` |
| `powerworks_run_finished` | `result`: `victory`, `defeat` or `retreat`; `encounters_cleared`: integer; `minutes`: rounded wall-clock minutes |
| `arcade_game_started` | `game_id`: `artillery`, `patience`, `sweep`, `relay` or `match` |
| `arcade_game_finished` | `game_id`; `won`: boolean |
| `game_started` | `game`: `reclamation`, `expedition` or `duel` |
| `game_finished` | `game`; `result`: `victory`, `defeat`, `draw`, `completed`, `retreat` or `abandoned`, as applicable |
| `creature_generated` | `signed_in`: boolean; `destination`: `showroom` or `owned` |
| `story_part_opened` | `era`: a key from the bundled chronicle |

Approved common SDK fields are `$session_id`, `$referring_domain` (domain only), `$device_type`, `$browser`, `$os`, `$host`, `$lib`, `$lib_version`, and sanitized `$pathname`. Anonymous `distinct_id`, the public ingestion token, and protocol privacy flags are also required. No caller can add arbitrary fields through `track`.

Starts occur on beginning play or a fresh auto-started Arcade deal. Resuming a saved game does not count another start. Terminals follow accepted game state, not playback frames or re-renders. Reclamation's explicit abandon/discard records abandonment; leaving a saved match open does not. Patience and Match have no engine loss condition. Powerworks' local timing metadata contains only a timestamp, never a seed or creature ID. Reloads preserve a known run start; a pre-analytics saved run can only measure time since this visit.

## Verification and brief drift

The web suite, including the design-system guards, passes: 2,120 tests in 156 files. Typecheck and production build pass. `node apps/web/scripts/checkAnalyticsBundle.cjs` verifies that PostHog and era validation stay outside the initial import graph and reports size deltas.

The brief refers to React Router v5 and a bundle-budget file. The current base uses the current router API, and `bundleBoundaries.test.js` explicitly forbids restoring fixed asset-size thresholds. This implementation preserves both decisions. Against base `427f8d14`, initial JavaScript grows by 6,224 bytes raw / 2,460 bytes gzip. The separate SDK chunk is 174,072 bytes raw / 56,226 bytes gzip.

Paint checks cover `/privacy`, its footer link and the style guide at 390 and 1280 pixels, under light and dark browser preferences. The site currently has one dark palette for both preferences. The existing Switch thumb was hard to see under a light preference; its shared token colors now remain visible in both. No layout overflow or page errors were observed. Keyboard opt-out persists through reload. Local development sent no analytics requests. Screenshots and logs are under `C:/dev/art-data/xalians-platform/analytics/`.
