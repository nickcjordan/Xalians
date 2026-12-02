import type { BlendPace } from '@xalians/rules/dungeon/blend';
import { analyticsAllowed, track } from './analytics';
import { useEffect, useRef } from 'react';

// The local deal token only detects a new game; it is never sent to analytics.
export function useArcadeStart(gameId: string, deal: string, fresh = true) {
  const previous = useRef<string | undefined>(fresh ? undefined : deal);
  useEffect(() => {
    if (previous.current === deal) return;
    previous.current = deal;
    void track('arcade_game_started', { game_id: gameId });
  }, [gameId, deal]);
}

type RunSnapshot = { room: number; phase: string; pace?: BlendPace };
const endings: Record<string, string> = { won: 'victory', lost: 'defeat', retreated: 'retreat' };

// Observe accepted engine transitions, never presentation re-renders or replay.
export function powerworksAnalytics(mode: 'turn' | 'classic' | 'blend') {
  const storageKey = `xalians.analytics.powerworks.${mode}.startedAt`;
  let startedAt = Date.now();
  try {
    const saved = Number(localStorage.getItem(storageKey));
    if (saved > 0 && saved <= startedAt) startedAt = saved;
  } catch { /* Duration can still be measured for this visit. */ }
  return {
    begin(pace: BlendPace = "standard") {
      startedAt = Date.now();
      if (analyticsAllowed()) {
        try { localStorage.setItem(storageKey, String(startedAt)); } catch { /* Optional analytics. */ }
      }
      void track('powerworks_run_started', { mode, ...(mode === 'blend' ? { pace } : {}) });
    },
    transition(before: RunSnapshot, after: RunSnapshot) {
      if (before.phase === after.phase && before.room === after.room) return;
      const result = endings[after.phase];
      const fighting = before.phase === 'turn' || before.phase === 'planning';
      const enteredFight = after.room !== before.room;
      if ((fighting || enteredFight) && (after.phase === 'camp' || result)) {
        void track('powerworks_encounter_finished', { index: (enteredFight ? after.room : before.room) + 1, result: after.phase === 'camp' ? 'victory' : result });
      }
      if (result && !endings[before.phase]) {
        const cleared = after.room + Number(after.phase === 'won' || (before.phase === 'camp' && !enteredFight));
        void track('powerworks_run_finished', { result, ...(mode === 'blend' ? { pace: after.pace ?? 'standard' } : {}), encounters_cleared: cleared, minutes: Math.max(0, Math.round((Date.now() - startedAt) / 60000)) });
        try { localStorage.removeItem(storageKey); } catch { /* Optional analytics. */ }
      }
    },
  };
}
