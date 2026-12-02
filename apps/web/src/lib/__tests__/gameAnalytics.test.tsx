import * as React from 'react';
import { vi } from 'vitest';
import { renderHook } from '@testing-library/react';
import { powerworksAnalytics, useArcadeStart } from '../gameAnalytics';
import { track } from '../analytics';

vi.mock('../analytics', () => ({ analyticsAllowed: () => true, track: vi.fn() }));
beforeEach(() => { vi.clearAllMocks(); localStorage.clear(); });

it.each(['turn', 'classic', 'blend'] as const)('records %s run, encounters and terminal result once at accepted transitions', (mode) => {
  vi.spyOn(Date, 'now').mockReturnValueOnce(60000).mockReturnValueOnce(60000).mockReturnValue(180000);
  const a = powerworksAnalytics(mode);
  a.begin();
  a.transition({ room: 0, phase: mode === 'turn' ? 'turn' : 'planning' }, { room: 0, phase: 'camp' });
  a.transition({ room: 0, phase: 'camp' }, { room: 0, phase: 'retreated' });
  a.transition({ room: 0, phase: 'retreated' }, { room: 0, phase: 'retreated' });
  expect(track).toHaveBeenNthCalledWith(1, 'powerworks_run_started', { mode, ...(mode === 'blend' ? { pace: 'standard' } : {}) });
  expect(track).toHaveBeenNthCalledWith(2, 'powerworks_encounter_finished', { index: 1, result: 'victory' });
  expect(track).toHaveBeenNthCalledWith(3, 'powerworks_run_finished', { result: 'retreat', encounters_cleared: 1, minutes: 2, ...(mode === 'blend' ? { pace: 'standard' } : {}) });
  expect(track).toHaveBeenCalledTimes(3);
  vi.restoreAllMocks();
});
it.each([['won', 'victory', 4], ['lost', 'defeat', 3], ['retreated', 'retreat', 3]])('records %s without leaking the run', (phase, result, cleared) => {
  powerworksAnalytics('turn').transition({ room: 3, phase: 'turn' }, { room: 3, phase });
  expect(track).toHaveBeenCalledWith('powerworks_run_finished', expect.objectContaining({ result, encounters_cleared: cleared }));
  expect(JSON.stringify(vi.mocked(track).mock.calls)).not.toMatch(/seed|creature|account/);
});
it('deduplicates Arcade starts through StrictMode and counts new deals, without sending their tokens', () => {
  const wrapper = ({ children }: { children: React.ReactNode }) => <React.StrictMode>{children}</React.StrictMode>;
  const { rerender } = renderHook(({ deal }) => useArcadeStart('relay', deal), { initialProps: { deal: 'private-seed' }, wrapper });
  rerender({ deal: 'private-seed' });
  rerender({ deal: 'new-private-seed' });
  expect(track).toHaveBeenCalledTimes(2);
  expect(track).toHaveBeenCalledWith('arcade_game_started', { game_id: 'relay' });
  expect(JSON.stringify(vi.mocked(track).mock.calls)).not.toContain('private-seed');
});
it('resuming a saved Arcade deal does not count a new start', () => {
  const { rerender } = renderHook(({ deal }) => useArcadeStart('patience', deal, false), { initialProps: { deal: 'saved' } });
  expect(track).not.toHaveBeenCalled();
  rerender({ deal: 'new' });
  expect(track).toHaveBeenCalledTimes(1);
});
it('counts an encounter lost to opening enemy turns during advance without overcounting cleared rooms', () => {
  powerworksAnalytics('turn').transition({ room: 0, phase: 'camp' }, { room: 1, phase: 'lost' });
  expect(track).toHaveBeenCalledWith('powerworks_encounter_finished', { index: 2, result: 'defeat' });
  expect(track).toHaveBeenCalledWith('powerworks_run_finished', expect.objectContaining({ result: 'defeat', encounters_cleared: 1 }));
});

it.each(['standard', 'challenge', 'quick'] as const)('records actual %s pace at start and saved-run finish', pace => {
  powerworksAnalytics('blend').begin(pace);
  expect(track).toHaveBeenCalledWith('powerworks_run_started', { mode: 'blend', pace });
  powerworksAnalytics('blend').transition({ room: 0, phase: 'planning', pace }, { room: 0, phase: 'lost', pace });
  expect(track).toHaveBeenCalledWith('powerworks_run_finished', expect.objectContaining({ result: 'defeat', pace }));
});
