import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest';

const mock = vi.hoisted(() => {
  const client = { capture: vi.fn(), opt_out_capturing: vi.fn(), opt_in_capturing: vi.fn(), set_config: vi.fn(), get_distinct_id: () => 'anonymous-test-id' };
  return { client, init: vi.fn((_key: string, _config: unknown, _name: string) => client) };
});
vi.mock('posthog-js/dist/module.slim.no-external', () => ({ default: { init: mock.init } }));
vi.mock('../../config/analytics', () => ({ POSTHOG_KEY: 'public-test-key', POSTHOG_HOST: 'https://us.i.posthog.com' }));

beforeEach(() => {
  vi.resetModules();
  vi.clearAllMocks();
  vi.stubEnv('PROD', true);
  vi.stubEnv('MODE', 'production');
  localStorage.clear();
  vi.stubGlobal('location', new URL('https://xalians.com/'));
  vi.spyOn(window, 'requestAnimationFrame').mockImplementation((callback) => { callback(0); return 1; });
  Object.defineProperty(navigator, 'globalPrivacyControl', { configurable: true, value: false });
  Object.defineProperty(navigator, 'doNotTrack', { configurable: true, value: '0' });
});
afterEach(() => { vi.unstubAllEnvs(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

describe('privacy gates', () => {
  it.each(['localhost', '127.0.0.1', '[::1]', 'demo.localhost'])('does nothing on %s', async (host) => {
    vi.stubGlobal('location', new URL(`http://${host}/`));
    const a = await import('../analytics');
    await a.track('game_started', { game: 'duel' });
    await a.pageview('/');
    expect(mock.init).not.toHaveBeenCalled();
    expect(mock.client.capture).not.toHaveBeenCalled();
  });
  it.each(['development', 'test', 'gpc', 'dnt', 'optout', 'empty'])('does nothing for %s', async (gate) => {
    if (gate === 'development') vi.stubEnv('PROD', false);
    if (gate === 'test') vi.stubEnv('MODE', 'test');
    if (gate === 'gpc') Object.defineProperty(navigator, 'globalPrivacyControl', { value: true });
    if (gate === 'dnt') Object.defineProperty(navigator, 'doNotTrack', { value: '1' });
    if (gate === 'optout') localStorage.setItem('xalians.analytics.optOut', '1');
    if (gate === 'empty') vi.doMock('../../config/analytics', () => ({ POSTHOG_KEY: '', POSTHOG_HOST: 'https://us.i.posthog.com' }));
    const a = await import('../analytics');
    await a.track('game_started', { game: 'duel' });
    await a.pageview('/');
    expect(mock.init).not.toHaveBeenCalled();
    expect(mock.client.capture).not.toHaveBeenCalled();
    vi.doMock('../../config/analytics', () => ({ POSTHOG_KEY: 'public-test-key', POSTHOG_HOST: 'https://us.i.posthog.com' }));
  });
  it('cancels pending work immediately when opted out', async () => {
    const a = await import('../analytics');
    const pending = a.track('game_started', { game: 'duel' });
    a.setOptedOut(true);
    await pending;
    expect(mock.init).not.toHaveBeenCalled();
    expect(mock.client.capture).not.toHaveBeenCalled();
  });
  it('applies opt-out to an initialized client and sends no opt-in event', async () => {
    const a = await import('../analytics');
    await a.track('game_started', { game: 'duel' });
    expect(mock.init).toHaveBeenCalledTimes(1);
    a.setOptedOut(true);
    await a.pageview('/privacy');
    expect(mock.client.opt_out_capturing).toHaveBeenCalled();
    expect(mock.client.capture).toHaveBeenCalledTimes(1);
    a.setOptedOut(false);
    expect(mock.client.opt_in_capturing).toHaveBeenCalledWith({ captureEventName: false });
  });
});

describe('outbound privacy contract', () => {
  it('transports blend starts through the real allowlist with no extra data', async () => {
    const a = await import('../analytics');
    await a.track('powerworks_run_started', { mode: 'blend', seed: 'private', account_id: 'private' });
    expect(mock.client.capture).toHaveBeenCalledWith('powerworks_run_started', { mode: 'blend' });
    expect(a.collapsePath('/powerworks/blend?seed=private')).toBe('/powerworks/blend');
    const config = mock.init.mock.calls[0][1] as any;
    expect(config.before_send({ event: 'powerworks_run_started', properties: { mode: 'blend', email: 'private' } }).properties)
      .toMatchObject({ mode: 'blend' });
    expect(JSON.stringify(config.before_send({ event: 'powerworks_run_started', properties: { mode: 'blend', seed: 'private' } })))
      .not.toContain('private');
  });
  it.each([
    ['/xalian/secret?email=a@b.com#seed', '/xalian/:id'], ['/user/account123', '/user/:id'],
    ['/trade/new', '/trade/new'], ['/trade/secret', '/trade/:id'],
    ['/encyclopedia/story/unbirth', '/encyclopedia/story/:id'], ['/anything/typed', '/:unknown'],
    ['/privacy?token=secret', '/privacy'], ['/xalian/:id', '/xalian/:id'],
  ])('collapses %s', async (path, expected) => {
    const a = await import('../analytics');
    expect(a.collapsePath(path)).toBe(expected);
  });
  it('drops personal keys and rejects arbitrary values and unknown events', async () => {
    const a = await import('../analytics');
    const unsafe = { game: 'duel', account_id: '123', userId: '123', email: 'a@b.com', seed: 'secret', creature_id: '456', text: 'typed' };
    expect(a.safeProperties('game_started', unsafe)).toEqual({ game: 'duel' });
    expect(a.safeProperties('game_started', { game: 'a@b.com' })).toBeNull();
    expect(a.safeProperties('email_a@b.com', unsafe)).toBeNull();
    expect(a.safeProperties('$pageview', { path: '/user/private' })).toBeNull();
    await a.track('game_started', unsafe);
    expect(mock.client.capture).toHaveBeenCalledWith('game_started', { game: 'duel' });
  });
  it('strips SDK-added URLs, identifiers, person data and unknown events before transport', async () => {
    const a = await import('../analytics');
    await a.pageview('/xalian/private?seed=secret');
    const config = mock.init.mock.calls[0][1] as any;
    const event = config.before_send({ event: '$pageview', properties: { path: '/xalian/:id', $current_url: 'https://xalians.com/user/private', email: 'a@b.com', $set: { name: 'Private' }, seed: 'secret' } });
    expect(event.properties).toEqual({ path: '/xalian/:id', $host: 'xalians.com', $pathname: '/xalian/:id', token: 'public-test-key', distinct_id: 'anonymous-test-id', $process_person_profile: false, $geoip_disable: true });
    expect(config.before_send({ event: '$autocapture', properties: {} })).toBeNull();
    a.setOptedOut(true);
    expect(config.before_send(event)).toBeNull();
    expect(config).toMatchObject({ persistence: 'localStorage', autocapture: false, capture_pageview: false, capture_pageleave: false, disable_session_recording: true, disable_surveys: true, capture_heatmaps: false, person_profiles: 'never', disable_external_dependency_loading: true, ip: false });
  });
  it('fails closed when storage reads work but writes fail', async () => {
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('blocked'); });
    const a = await import('../analytics');
    await a.pageview('/');
    expect(mock.init).not.toHaveBeenCalled();
    expect(a.setOptedOut(true)).toBe(false);
    expect(a.isOptedOut()).toBe(true);
  });
  it('aborts pending requests and old retries permanently on opt-out', async () => {
    const a = await import('../analytics');
    await a.pageview('/');
    const config = mock.init.mock.calls[0][1] as any;
    const oldSignal = config.fetch_options.signal;
    expect(oldSignal.aborted).toBe(false);
    a.setOptedOut(false);
    expect(oldSignal.aborted).toBe(true);
    const repeatedOptInSignal = mock.client.set_config.mock.calls[0][0].fetch_options.signal;
    expect(repeatedOptInSignal.aborted).toBe(false);
    a.setOptedOut(true);
    expect(oldSignal.aborted).toBe(true);
    expect(repeatedOptInSignal.aborted).toBe(true);
    a.setOptedOut(false);
    const newConfig = mock.client.set_config.mock.calls[1][0];
    expect(newConfig.fetch_options.signal.aborted).toBe(false);
    expect(config.fetch_options.signal.aborted).toBe(true);
    expect(config).toMatchObject({ api_transport: 'fetch', disable_beacon: true });
  });
  it('keeps coarse traffic and session properties, never full URLs or query strings', async () => {
    const a = await import('../analytics');
    await a.pageview('/');
    const config = mock.init.mock.calls[0][1] as any;
    const properties = config.before_send({ event: '$pageview', properties: { path: '/privacy', $session_id: '019abcdef-1234-1234-1234-123456789abc', $device_type: 'Desktop', $browser: 'Chrome', $os: 'Windows', $lib: 'web', $lib_version: '1.456.4', $referring_domain: 'search.example.com', $referrer: 'https://search.example.com/?email=secret', $initial_referrer: 'https://private.example/path?seed=secret', $current_url: 'https://xalians.com/?account=secret', $pathname: '/privacy?secret' } }).properties;
    expect(properties).toMatchObject({ $device_type: 'Desktop', $browser: 'Chrome', $os: 'Windows', $lib: 'web', $lib_version: '1.456.4', $referring_domain: 'search.example.com', $pathname: '/privacy' });
    for (const key of ['$current_url', '$referrer', '$initial_referrer']) expect(properties).not.toHaveProperty(key);
    expect(JSON.stringify(properties)).not.toMatch(/secret|\?/);
  });
  it('accepts every era from the chronicle used by the encyclopedia', async () => {
    const a = await import('../analytics');
    const { getEras } = await import('../../lore/chronicle');
    for (const era of getEras()) {
      await a.track('story_part_opened', { era: era.key });
      expect(a.safeProperties('story_part_opened', { era: era.key })).toEqual({ era: era.key });
    }
    expect(a.safeProperties('story_part_opened', { era: 'typed text' })).toBeNull();
  });
});

it('allows only three coarse pace values while preserving legacy callers', async () => {
  const a = await import('../analytics');
  for (const pace of ['standard', 'challenge', 'quick']) {
    expect(a.safeProperties('powerworks_run_started', { mode: 'blend', pace, seed: 'private' })).toEqual({ mode: 'blend', pace });
    expect(a.safeProperties('powerworks_run_finished', { result: 'victory', encounters_cleared: 4, minutes: 10, pace })).toEqual({ result: 'victory', encounters_cleared: 4, minutes: 10, pace });
  }
  for (const pace of ['private', null, 1, {}]) {
    expect(a.safeProperties('powerworks_run_started', { mode: 'blend', pace })).toBeNull();
    expect(a.safeProperties('powerworks_run_finished', { result: 'victory', encounters_cleared: 4, minutes: 10, pace })).toBeNull();
  }
  expect(a.safeProperties('powerworks_run_started', { mode: 'classic' })).toEqual({ mode: 'classic' });
});
