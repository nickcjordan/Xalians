import { readFileSync, readdirSync, statSync } from "node:fs";
import path from "node:path";
import { createHash } from "node:crypto";
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  createPowerworksSound,
  MASTER_GAIN,
  resolveSound,
  SOUND_KINDS,
  SOUND_STORAGE_KEY,
  synthesizeSound,
} from "./powerworksSound";
import { FILE_CUES, SOUND_ASSET_URLS } from "./powerworksSoundCatalog";
function fakeAudio() {
  const param = () => ({
    value: 0,
    setValueAtTime: vi.fn(),
    linearRampToValueAtTime: vi.fn(),
    exponentialRampToValueAtTime: vi.fn(),
  });
  const node = () => ({
    start: vi.fn(),
    stop: vi.fn(),
    disconnect: vi.fn(),
    connect: vi.fn((next) => next),
    onended: null as null | (() => void),
  });
  const spy = {
    currentTime: 3,
    state: "running",
    destination: {},
    resume: vi.fn(() => Promise.resolve()),
    close: vi.fn(() => Promise.resolve()),
    createWaveShaper: vi.fn(() =>
      Object.assign(node(), { curve: null as Float32Array | null })
    ),
    createGain: vi.fn(() => Object.assign(node(), { gain: param() })),
    createOscillator: vi.fn(() =>
      Object.assign(node(), { frequency: param() })
    ),
    createBufferSource: vi.fn(() =>
      Object.assign(node(), { buffer: null as AudioBuffer | null })
    ),
    decodeAudioData: vi.fn(async () => ({ duration: 0.4 } as AudioBuffer)),
  };
  const fetcher = vi.fn<typeof fetch>(
    async () =>
      ({ ok: true, arrayBuffer: async () => new ArrayBuffer(8) } as Response)
  );
  return { audio: spy as unknown as AudioContext, spy, fetcher };
}
const flush = async () => {
  for (let i = 0; i < 12; i++) await Promise.resolve();
};
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  localStorage.clear();
});
describe("shared Powerworks sound", () => {
  it("does no audio work until a gesture, then caches local assets at unity gain", async () => {
    const { audio, spy, fetcher } = fakeAudio(),
      context = vi.fn(() => audio);
    const sound = createPowerworksSound({ context, fetch: fetcher });
    for (const kind of SOUND_KINDS) sound.play({ kind });
    expect(context).not.toHaveBeenCalled();
    expect(fetcher).not.toHaveBeenCalled();
    expect(spy.decodeAudioData).not.toHaveBeenCalled();
    expect(sound.muted).toBe(false);
    sound.unlock();
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(40);
    expect(spy.decodeAudioData).toHaveBeenCalledTimes(40);
    expect(
      fetcher.mock.calls.every(
        ([url]) => typeof url === "string" && !/^(https?:|data:)/.test(url)
      )
    ).toBe(true);
    sound.play({ kind: "hit" });
    await flush();
    expect(spy.createBufferSource).toHaveBeenCalledOnce();
    expect(
      spy.createBufferSource.mock.results[0].value.start
    ).toHaveBeenCalledOnce();
    expect(spy.createGain.mock.results[0].value.gain.value).toBe(MASTER_GAIN);
    expect(MASTER_GAIN).toBe(1);
    sound.unlock();
    await flush();
    expect(context).toHaveBeenCalledOnce();
    expect(fetcher).toHaveBeenCalledTimes(40);
  });
  it.each(SOUND_KINDS)(
    "resolves and plays both variants for %s",
    async (kind) => {
      const { audio, spy, fetcher } = fakeAudio(),
        sound = createPowerworksSound({ context: () => audio, fetch: fetcher });
      sound.unlock();
      await flush();
      const primary = resolveSound({ kind }),
        alternate = resolveSound({ kind }, true);
      expect(primary).not.toEqual(alternate);
      sound.play({ kind });
      sound.play({ kind });
      await flush();
      if (primary.type === "file") {
        expect(primary.url).toBeTruthy();
        expect(alternate.type).toBe("file");
        expect(spy.createBufferSource).toHaveBeenCalledTimes(2);
        expect(spy.createOscillator).not.toHaveBeenCalled();
      } else {
        expect(spy.createOscillator).toHaveBeenCalled();
        expect(spy.createBufferSource).not.toHaveBeenCalled();
      }
      sound.dispose();
    }
  );
  it("distinguishes six hit bands and handles invalid sizes", () => {
    const cues = [0, 0.5, 1].flatMap((size) =>
      [false, true].map((strong) => resolveSound({ kind: "hit", size, strong }))
    );
    expect(
      new Set(cues.map((cue) => cue.type === "file" && cue.asset)).size
    ).toBe(6);
    expect(resolveSound({ kind: "hit", size: NaN })).toEqual(
      resolveSound({ kind: "hit" })
    );
    expect(resolveSound({ kind: "hit", size: -10 })).toEqual(
      resolveSound({ kind: "hit", size: 0 })
    );
    expect(resolveSound({ kind: "hit", size: 10 })).toEqual(
      resolveSound({ kind: "hit", size: 1 })
    );
  });
  it("ships every mapped licensed file, decoded levels near -16 LUFS and less than 1.5 MB of MP3s", () => {
    const dir = path.resolve(process.cwd(), "src/lib/sfx/assets") + "/",
      manifest = JSON.parse(readFileSync(dir + "manifest.json", "utf8")),
      names = Object.values(FILE_CUES).flat();
    expect(SOUND_ASSET_URLS).toHaveLength(40);
    expect(new Set(names).size).toBe(40);
    expect(
      readdirSync(dir)
        .filter((name) => name.endsWith(".mp3"))
        .sort()
    ).toEqual([...names].sort());
    expect(
      names.reduce((total, name) => total + statSync(dir + name).size, 0)
    ).toBeLessThan(1_500_000);
    for (const asset of names) {
      const entry = manifest.find((e: { asset: string }) => e.asset === asset);
      if (entry.event.kind === "heal") {
        expect(entry).toMatchObject({ license: "Generated for Xalians", source: "Generated for Xalians" });
        expect(entry.script).toContain("synth-4");
      } else {
        expect(entry.license).toBe("CC0-1.0");
        expect(entry.sourceUrl).toMatch(/^https:\/\/kenney.nl\/assets\//);
        expect(entry.archiveSha256).toMatch(/^[a-f0-9]{64}$/);
      }
      expect(
        resolveSound(entry.event, entry.variant === "alternate")
      ).toMatchObject({ type: "file", asset });
      expect(
        createHash("sha256")
          .update(readFileSync(dir + asset))
          .digest("hex")
      ).toBe(entry.assetSha256);
      expect(entry.integratedLufs).toBeGreaterThan(-17);
      expect(entry.integratedLufs).toBeLessThan(-15);
      expect(entry.truePeakDbfs).toBeLessThan(-1);
    }
    expect(readFileSync(dir + "LICENSES.md", "utf8")).toContain("CC0");
    for (const primary of manifest.filter((entry: { referenceSample?: string; variant: string }) => entry.referenceSample && entry.variant === "primary")) {
      const alternate = manifest.find((entry: { name: string }) => entry.name === primary.event.kind + "-alternate");
      expect(alternate.originalFile).toBe(primary.originalFile);
      expect(alternate.referenceSha256).toBe(primary.referenceSha256);
      expect(alternate.processing).toContain("+1 semitone");
    }
  });
  it("persists mute, gates both cue types and cancels active tails", async () => {
    const { audio, spy, fetcher } = fakeAudio(),
      sound = createPowerworksSound({ context: () => audio, fetch: fetcher });
    sound.unlock();
    await flush();
    sound.play({ kind: "victory" });
    sound.play({ kind: "tap" });
    await flush();
    sound.setMuted(true);
    expect(localStorage.getItem(SOUND_STORAGE_KEY)).toBe("true");
    expect(
      spy.createGain.mock.results[0].value.gain.setValueAtTime
    ).toHaveBeenLastCalledWith(0, 3);
    expect(
      spy.createBufferSource.mock.results[0].value.stop
    ).toHaveBeenCalledOnce();
    expect(
      spy.createOscillator.mock.results[0].value.stop
    ).toHaveBeenLastCalledWith();
    spy.createBufferSource.mockClear();
    spy.createOscillator.mockClear();
    for (const kind of SOUND_KINDS) sound.play({ kind });
    await flush();
    expect(spy.createBufferSource).not.toHaveBeenCalled();
    expect(spy.createOscillator).not.toHaveBeenCalled();
    expect(createPowerworksSound().muted).toBe(true);
    sound.setMuted(false);
    sound.play({ kind: "tap" });
    expect(spy.createOscillator).toHaveBeenCalledOnce();
    expect(createPowerworksSound().muted).toBe(false);
  });
  it("defers downloads under remembered mute until unmute", async () => {
    localStorage.setItem(SOUND_STORAGE_KEY, "true");
    const { audio, fetcher } = fakeAudio(),
      sound = createPowerworksSound({ context: () => audio, fetch: fetcher });
    sound.unlock();
    await flush();
    expect(fetcher).not.toHaveBeenCalled();
    sound.setMuted(false);
    await flush();
    expect(fetcher).toHaveBeenCalledTimes(40);
  });
  it.each(["stop", "mute", "dispose", "stale"])(
    "prevents pending cues after %s",
    async (action) => {
      const { audio, spy, fetcher } = fakeAudio();
      let complete!: (buffer: AudioBuffer) => void;
      const pending = new Promise<AudioBuffer>((resolve) => {
        complete = resolve;
      });
      spy.decodeAudioData.mockImplementation(() => pending);
      const sound = createPowerworksSound({
          context: () => audio,
          fetch: fetcher,
        }),
        now = vi.spyOn(performance, "now").mockReturnValue(0);
      sound.unlock();
      sound.play({ kind: "knockout" });
      await flush();
      if (action === "stop") sound.stop();
      if (action === "mute") {
        sound.setMuted(true);
        sound.setMuted(false);
      }
      if (action === "dispose") {
        sound.dispose();
        sound.unlock();
      }
      if (action === "stale") now.mockReturnValue(251);
      complete({ duration: 0.4 } as AudioBuffer);
      await flush();
      expect(spy.createBufferSource).not.toHaveBeenCalled();
    }
  );
  it("disconnects finished voices and closes its context", async () => {
    const { audio, spy, fetcher } = fakeAudio(),
      sound = createPowerworksSound({ context: () => audio, fetch: fetcher });
    sound.unlock();
    await flush();
    sound.play({ kind: "victory" });
    await flush();
    const source = spy.createBufferSource.mock.results[0].value;
    source.onended?.();
    expect(source.disconnect).toHaveBeenCalledOnce();
    sound.stop();
    expect(source.stop).not.toHaveBeenCalled();
    sound.play({ kind: "tap" });
    sound.dispose();
    expect(spy.close).toHaveBeenCalledOnce();
    spy.createOscillator.mockClear();
    sound.play({ kind: "tap" });
    expect(spy.createOscillator).not.toHaveBeenCalled();
  });
  it("survives unavailable audio, failed storage/requests/decoding and rejected resume/close", async () => {
    vi.stubGlobal("AudioContext", undefined);
    vi.stubGlobal("webkitAudioContext", undefined);
    const sound = createPowerworksSound({
      storage: () => {
        throw new Error("denied");
      },
    });
    expect(() => {
      sound.unlock();
      sound.play({ kind: "hit" });
      sound.setMuted(true);
      sound.dispose();
    }).not.toThrow();
    const broken = createPowerworksSound({
      context: () => {
        throw new Error("denied");
      },
    });
    expect(() => {
      broken.unlock();
      broken.play({ kind: "tap" });
      broken.dispose();
    }).not.toThrow();
    const { audio, spy, fetcher } = fakeAudio();
    spy.resume.mockRejectedValue(new Error("blocked"));
    spy.close.mockRejectedValue(new Error("closed"));
    fetcher.mockRejectedValue(new Error("network"));
    const rejected = createPowerworksSound({
      context: () => audio,
      fetch: fetcher,
    });
    rejected.unlock();
    rejected.play({ kind: "hit" });
    await flush();
    expect(spy.createBufferSource).not.toHaveBeenCalled();
    fetcher.mockResolvedValue({
      ok: true,
      arrayBuffer: async () => new ArrayBuffer(8),
    } as Response);
    spy.decodeAudioData.mockRejectedValue(new Error("decode"));
    rejected.play({ kind: "hit" });
    await flush();
    expect(spy.createBufferSource).not.toHaveBeenCalled();
    rejected.dispose();
    await flush();
  });
  it.each(["tap", "yourTurn", "intentChanged"] as const)(
    "bounds both synth envelopes for %s",
    (kind) => {
      for (const alternate of [false, true]) {
        const { audio, spy } = fakeAudio();
        synthesizeSound(
          audio,
          audio.destination,
          { kind },
          undefined,
          alternate
        );
        for (const result of spy.createOscillator.mock.results) {
          expect(result.value.start.mock.calls[0][0]).toBeGreaterThanOrEqual(3);
          expect(result.value.stop.mock.calls[0][0]).toBeLessThan(3.4);
        }
      }
    }
  );
});
