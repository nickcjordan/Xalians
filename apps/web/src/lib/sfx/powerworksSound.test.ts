import { afterEach, describe, expect, it, vi } from "vitest";
import { createPowerworksSound, MASTER_GAIN, SOUND_KINDS, SOUND_STORAGE_KEY, synthesizeSound } from "./powerworksSound";

function fakeAudio() {
  const param = () => ({ value: 0, setValueAtTime: vi.fn(), linearRampToValueAtTime: vi.fn(), exponentialRampToValueAtTime: vi.fn() });
  const nodes: { frequency?: ReturnType<typeof param>; gain?: ReturnType<typeof param>; start: ReturnType<typeof vi.fn>; stop: ReturnType<typeof vi.fn>; connect: ReturnType<typeof vi.fn>; disconnect: ReturnType<typeof vi.fn> }[] = [];
  const node = () => {
    const value = { start: vi.fn(), stop: vi.fn(), disconnect: vi.fn(), connect: vi.fn((next) => next) };
    nodes.push(value);
    return value;
  };
  const audio = {
    currentTime: 3, state: "running", destination: {}, resume: vi.fn(() => Promise.resolve()), close: vi.fn(() => Promise.resolve()),
    createGain: vi.fn(() => Object.assign(node(), { gain: param() })),
    createOscillator: vi.fn(() => Object.assign(node(), { frequency: param() })),
  };
  return { audio: audio as unknown as AudioContext, nodes, spy: audio };
}

afterEach(() => { vi.unstubAllGlobals(); localStorage.clear(); });

describe("shared Powerworks sound", () => {
  it("creates no context and schedules nothing until a gesture, then defaults on", () => {
    const { audio, spy } = fakeAudio();
    const context = vi.fn(() => audio);
    const sound = createPowerworksSound({ context });
    sound.play({ kind: "hit" });
    expect(context).not.toHaveBeenCalled();
    expect(sound.muted).toBe(false);
    sound.unlock();
    sound.play({ kind: "hit" });
    expect(context).toHaveBeenCalledTimes(1);
    expect(spy.resume).toHaveBeenCalled();
    expect(spy.createOscillator).toHaveBeenCalledTimes(2);
    expect(spy.createGain.mock.results[0].value.gain.value).toBe(MASTER_GAIN);
    sound.unlock();
    expect(context).toHaveBeenCalledTimes(1);
  });

  it("persists mute, gates cues and silences already playing tails via master gain", () => {
    const { audio, spy } = fakeAudio();
    const sound = createPowerworksSound({ context: () => audio });
    sound.unlock();
    sound.play({ kind: "victory" });
    sound.setMuted(true);
    expect(localStorage.getItem(SOUND_STORAGE_KEY)).toBe("true");
    expect(spy.createGain.mock.results[0].value.gain.setValueAtTime).toHaveBeenLastCalledWith(0, 3);
    spy.createOscillator.mockClear();
    sound.play({ kind: "hit" });
    expect(spy.createOscillator).not.toHaveBeenCalled();
    expect(createPowerworksSound().muted).toBe(true);
    sound.setMuted(false);
    sound.play({ kind: "tap" });
    expect(spy.createOscillator).toHaveBeenCalledOnce();
    expect(createPowerworksSound().muted).toBe(false);
  });

  it.each(SOUND_KINDS)("renders a finite, bounded envelope for %s", (kind) => {
    const { audio, spy } = fakeAudio();
    const destination = audio.createGain();
    synthesizeSound(audio, destination, { kind });
    expect(spy.createOscillator.mock.results.length).toBeGreaterThan(0);
    for (const result of spy.createOscillator.mock.results) {
      expect(result.value.start.mock.calls[0][0]).toBeGreaterThanOrEqual(3);
      expect(result.value.stop.mock.calls[0][0]).toBeLessThan(4);
      expect(result.value.frequency.exponentialRampToValueAtTime.mock.calls[0][0]).toBeGreaterThan(0);
    }
  });

  it("scales hits by size and adds a distinct low body for strong matchups", () => {
    const render = (size: number, strong = false) => {
      const { audio, spy } = fakeAudio();
      synthesizeSound(audio, audio.destination, { kind: "hit", size, strong });
      return spy.createOscillator.mock.results.map((r) => r.value.frequency.setValueAtTime.mock.calls[0][0]);
    };
    expect(render(0)[0]).toBeGreaterThan(render(1)[0]);
    expect(render(1, true)[1]).toBeLessThan(render(1)[1]);
    expect(render(NaN).every(Number.isFinite)).toBe(true);
  });

  it("stops queued voices for Skip and releases the context on dispose", () => {
    const { audio, spy } = fakeAudio();
    const sound = createPowerworksSound({ context: () => audio });
    sound.unlock();
    sound.play({ kind: "victory" });
    sound.stop();
    for (const result of spy.createOscillator.mock.results) expect(result.value.stop).toHaveBeenLastCalledWith();
    sound.dispose();
    expect(spy.close).toHaveBeenCalledOnce();
    spy.createOscillator.mockClear();
    sound.play({ kind: "tap" });
    expect(spy.createOscillator).not.toHaveBeenCalled();
  });

  it("survives unavailable audio, storage failures, constructor failures and rejected resume/close", async () => {
    vi.stubGlobal("AudioContext", undefined);
    vi.stubGlobal("webkitAudioContext", undefined);
    const sound = createPowerworksSound({ storage: () => { throw new Error("denied"); } });
    expect(() => { sound.unlock(); sound.play({ kind: "hit" }); sound.setMuted(true); sound.dispose(); }).not.toThrow();
    const broken = createPowerworksSound({ context: () => { throw new Error("denied"); } });
    expect(() => { broken.unlock(); broken.play({ kind: "tap" }); broken.dispose(); }).not.toThrow();
    const { audio, spy } = fakeAudio();
    spy.resume.mockRejectedValue(new Error("blocked"));
    spy.close.mockRejectedValue(new Error("closed"));
    const rejected = createPowerworksSound({ context: () => audio });
    rejected.unlock(); rejected.dispose();
    await Promise.resolve();
  });
});
