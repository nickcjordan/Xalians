import { afterEach, expect, it, vi } from 'vitest';

vi.mock('../../config/analytics', () => ({ POSTHOG_KEY: 'public-test-key', POSTHOG_HOST: 'https://us.i.posthog.com' }));
afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.unstubAllEnvs(); vi.restoreAllMocks(); });

it('the real SDK sends only safe data, uses no cookies, and cannot retry after opt-out', async () => {
  vi.stubEnv('PROD', true);
  vi.stubEnv('MODE', 'production');
  vi.stubGlobal('location', new URL('https://xalians.com/xalian/private?email=private@example.com'));
  localStorage.clear();
  const network: { url: string; options: RequestInit }[] = [];
  vi.stubGlobal('fetch', vi.fn(async (url: string, options: RequestInit) => {
    if (options.signal?.aborted) throw new DOMException('Aborted', 'AbortError');
    network.push({ url, options });
    return { status: 500, text: async () => '{}', headers: new Headers() };
  }));
  const cookie = vi.spyOn(Document.prototype, 'cookie', 'set');
  vi.spyOn(window, 'requestAnimationFrame').mockImplementation(callback => { callback(0); return 1; });
  const a = await import('../analytics');
  vi.useFakeTimers();
  const pending = a.pageview('/xalian/private?email=private@example.com');
  await vi.advanceTimersByTimeAsync(100);
  await pending;
  await vi.advanceTimersByTimeAsync(30);
  expect(network.length).toBeGreaterThan(0);
  const first = network[0];
  const payload = typeof first.options.body === 'string' ? first.options.body : await (first.options.body as Blob).text();
  expect(payload).not.toMatch(/private|example\.com|\$current_url|\$initial_referrer|\$referrer"|\$set"/);
  expect(payload).toContain('/xalian/:id');
  expect(first.options).toMatchObject({ credentials: 'omit', referrerPolicy: 'no-referrer' });
  expect(cookie).not.toHaveBeenCalled();
  a.setOptedOut(true);
  expect(first.options.signal?.aborted).toBe(true);
  const sent = network.length;
  await vi.advanceTimersByTimeAsync(15000);
  expect(network).toHaveLength(sent);
  a.setOptedOut(false);
  const resumed = a.pageview('/privacy');
  await vi.advanceTimersByTimeAsync(30);
  await resumed;
  expect(network).toHaveLength(sent + 1);
  expect(first.options.signal?.aborted).toBe(true);
  a.setOptedOut(true);
  expect(cookie).not.toHaveBeenCalled();
});
