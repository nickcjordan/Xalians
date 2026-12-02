import { POSTHOG_HOST, POSTHOG_KEY } from '../config/analytics';
import type { PostHog, PostHogConfig } from 'posthog-js/dist/module.slim.no-external';

export const OPT_OUT_KEY = 'xalians.analytics.optOut';
const CHANGE_EVENT = 'xalians:analytics-preference';
type Props = Record<string, unknown>;
const oneOf = (...values: unknown[]) => (value: unknown) => values.includes(value);
const count = (value: unknown) => typeof value === 'number' && Number.isInteger(value) && value >= 0 && value <= 100000;
const games = oneOf('reclamation', 'expedition', 'duel');
const arcade = oneOf('artillery', 'patience', 'sweep', 'relay', 'match');
const result = oneOf('victory', 'defeat', 'retreat', 'draw', 'completed', 'abandoned');
let storyEraKeys: Set<string> | undefined;
const pace = (value: unknown) => value === undefined || oneOf('standard', 'challenge', 'quick')(value);
const schemas: Record<string, Record<string, (value: unknown) => boolean>> = {
  powerworks_run_started: { mode: oneOf('turn', 'classic', 'blend'), pace },
  powerworks_encounter_finished: { index: count, result },
  powerworks_run_finished: { result: oneOf('victory', 'defeat', 'retreat'), encounters_cleared: count, minutes: count, pace },
  arcade_game_started: { game_id: arcade },
  arcade_game_finished: { game_id: arcade, won: oneOf(true, false) },
  game_started: { game: games },
  game_finished: { game: games, result },
  creature_generated: { signed_in: oneOf(true, false), destination: oneOf('showroom', 'owned') },
  story_part_opened: { era: (value) => typeof value === 'string' && (storyEraKeys?.has(value) ?? false) },
  $pageview: { path: (value) => typeof value === 'string' && collapsePath(value) === value },
};

// Only published route templates leave the browser. Unknown paths never leave.
const staticPaths = new Set([
  '/', '/overview', '/generator', '/privacy', '/account', '/trade/new', '/species', '/planets', '/glossary',
  '/duel', '/duel/reference', '/reclamation', '/long-return', '/powerworks', '/powerworks/classic', '/powerworks/blend',
  '/arcade', '/arcade/artillery', '/arcade/patience', '/arcade/sweep', '/arcade/relay', '/arcade/match',
  '/train', '/train/match', '/train/physics', '/encyclopedia', '/encyclopedia/story',
  '/encyclopedia/worlds', '/encyclopedia/species', '/encyclopedia/powers', '/encyclopedia/index',
]);
export function collapsePath(path: string): string {
  const clean = path.split(/[?#]/, 1)[0].replace(/\/+$/, '') || '/';
  if (staticPaths.has(clean)) return clean;
  if (/^\/(xalian|user|trade|species)\/[^/]+$/.test(clean)) return `/${clean.split('/')[1]}/:id`;
  if (/^\/encyclopedia\/(story|worlds|species|powers|index|entry)\/[^/]+$/.test(clean)) {
    return `/encyclopedia/${clean.split('/')[2]}/:id`;
  }
  return '/:unknown';
}

// Runtime schemas protect callers in JS, and discard both personal keys and
// arbitrary text disguised as an otherwise allowed property.
export function safeProperties(event: string, props: Props = {}): Props | null {
  const schema = Object.hasOwn(schemas, event) ? schemas[event] : undefined;
  if (!schema || !props || typeof props !== 'object') return null;
  const safe: Props = {};
  for (const [key, validate] of Object.entries(schema)) {
    if (!validate(props[key])) return null;
    if (props[key] !== undefined) safe[key] = props[key];
  }
  return safe;
}

let client: PostHog | undefined;
let loading: Promise<PostHog | undefined> | undefined;
let preferenceVersion = 0;
let memoryOptOut = false;
let transportController: AbortController | undefined;
let watchingPreference = false;
function transportOptions() {
  transportController?.abort();
  const controller = new AbortController();
  transportController = controller;
  // The SDK forwards fetch_options to native fetch, including this standard
  // signal. Old retries keep their aborted signal when consent is restored.
  return { cache: 'no-store' as RequestCache, get signal() {
    if (!analyticsAllowed()) controller.abort();
    return controller.signal;
  }, credentials: 'omit' as RequestCredentials, referrerPolicy: 'no-referrer' as ReferrerPolicy };
}
export function isOptedOut(): boolean {
  if (memoryOptOut) return true;
  try { return localStorage.getItem(OPT_OUT_KEY) === '1'; } catch { return true; }
}
export function analyticsAllowed(): boolean {
  if (!POSTHOG_KEY || !import.meta.env.PROD || import.meta.env.MODE === 'test' || typeof window === 'undefined') return false;
  const host = window.location.hostname.toLowerCase();
  if (host === 'localhost' || host.endsWith('.localhost') || host === '::1' || host === '[::1]' || /^127\./.test(host) || host === '0.0.0.0') return false;
  const nav = navigator as Navigator & { globalPrivacyControl?: boolean; msDoNotTrack?: string };
  if (nav.globalPrivacyControl || [nav.doNotTrack, nav.msDoNotTrack, (window as Window & { doNotTrack?: string }).doNotTrack].some((value) => value === '1' || value === 'yes')) return false;
  if (isOptedOut() || typeof window.fetch !== 'function') return false;
  // PostHog falls back to cookies when localStorage cannot be written.
  try {
    const probe = 'xalians.analytics.storageProbe';
    localStorage.setItem(probe, '1');
    const writable = localStorage.getItem(probe) === '1';
    localStorage.removeItem(probe);
    return writable;
  } catch { return false; }
}

export function setOptedOut(optedOut: boolean): boolean {
  preferenceVersion++;
  memoryOptOut = optedOut;
  let saved = true;
  try { localStorage.setItem(OPT_OUT_KEY, optedOut ? '1' : '0'); } catch { saved = false; memoryOptOut = true; }
  if (isOptedOut()) transportController?.abort();
  if (client) {
    if (isOptedOut()) client.opt_out_capturing();
    else if (analyticsAllowed()) {
      client.set_config({ fetch_options: transportOptions() });
      client.opt_in_capturing({ captureEventName: false });
    }
  }
  window.dispatchEvent(new Event(CHANGE_EVENT));
  return saved;
}
export function subscribePreference(listener: () => void): () => void {
  const storage = (event: StorageEvent) => {
    if (event.key === OPT_OUT_KEY || event.key === null) {
      preferenceVersion++;
      memoryOptOut = false;
      if (isOptedOut()) { transportController?.abort(); client?.opt_out_capturing(); }
      else if (client && analyticsAllowed()) {
        client.set_config({ fetch_options: transportOptions() });
        client.opt_in_capturing({ captureEventName: false });
      }
      listener();
    }
  };
  window.addEventListener(CHANGE_EVENT, listener);
  window.addEventListener('storage', storage);
  return () => {
    window.removeEventListener(CHANGE_EVENT, listener);
    window.removeEventListener('storage', storage);
  };
}

export const privacyConfig: Partial<PostHogConfig> = {
  api_host: POSTHOG_HOST,
  persistence: 'localStorage',
  opt_out_capturing_persistence_type: 'localStorage',
  autocapture: false,
  capture_pageview: false,
  capture_pageleave: false,
  disable_session_recording: true,
  disable_surveys: true,
  capture_heatmaps: false,
  capture_performance: false,
  capture_exceptions: false,
  capture_dead_clicks: false,
  rageclick: false,
  person_profiles: 'never',
  ip: false,
  respect_dnt: true,
  save_referrer: false,
  save_campaign_params: false,
  disable_external_dependency_loading: true,
  advanced_disable_flags: true,
  request_batching: false,
  api_transport: 'fetch',
  disable_beacon: true,
  disable_compression: true,
  before_send: (event) => {
    if (!event || !analyticsAllowed()) return null;
    const props = safeProperties(event.event, event.properties);
    if (!props) return null;
    // Rebuild from the coarse schema and approved SDK fields. Full URLs,
    // person properties, account identifiers and persisted extras are dropped.
    const coarse: Props = {};
    for (const key of ['$device_type', '$browser', '$os', '$lib', '$lib_version']) {
      const value = event.properties[key];
      if (typeof value === 'string' && /^[a-zA-Z0-9 ._-]{1,60}$/.test(value)) coarse[key] = value;
    }
    const session = event.properties.$session_id;
    if (typeof session === 'string' && /^[a-f0-9-]{32,36}$/i.test(session)) coarse.$session_id = session;
    let domain = event.properties.$referring_domain;
    try { domain = document.referrer ? new URL(document.referrer).hostname : domain; } catch { domain = undefined; }
    if (typeof domain === 'string' && /^(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,63}$/i.test(domain) && domain.length <= 253) coarse.$referring_domain = domain.toLowerCase();
    coarse.$host = window.location.hostname;
    coarse.$pathname = collapsePath(typeof props.path === 'string' ? props.path : window.location.pathname);
    event.properties = { ...props, ...coarse, token: POSTHOG_KEY, distinct_id: client?.get_distinct_id(), $process_person_profile: false, $geoip_disable: true };
    return event;
  },
};

function afterPaint(): Promise<void> {
  return new Promise((resolve) => window.requestAnimationFrame(() => window.setTimeout(resolve, 0)));
}
async function getClient(): Promise<PostHog | undefined> {
  if (!analyticsAllowed()) return undefined;
  if (client) return client;
  if (!loading) {
    loading = (async () => {
      await afterPaint();
      if (!analyticsAllowed()) return undefined;
      const { default: posthog } = await import('posthog-js/dist/module.slim.no-external');
      if (!analyticsAllowed()) return undefined;
      if (!watchingPreference) {
        subscribePreference(() => {});
        watchingPreference = true;
      }
      client = posthog.init(POSTHOG_KEY, { ...privacyConfig, fetch_options: transportOptions() }, 'xalians');
      return client;
    })().catch(() => undefined).finally(() => { loading = undefined; });
  }
  return loading;
}
export async function track(event: string, props: Props = {}): Promise<void> {
  if (!analyticsAllowed()) return;
  const version = preferenceVersion;
  if (event === 'story_part_opened' && !storyEraKeys) {
    try { storyEraKeys = new Set((await import('../lore/eraKeys')).storyEraKeys); } catch { return; }
  }
  const safe = safeProperties(event, props);
  if (!safe) return;
  const sdk = await getClient();
  if (sdk && version === preferenceVersion && analyticsAllowed()) sdk.capture(event, safe);
}
export function pageview(path: string): Promise<void> {
  return track('$pageview', { path: collapsePath(path) });
}
