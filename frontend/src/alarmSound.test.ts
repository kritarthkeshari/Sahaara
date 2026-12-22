import { afterEach, expect, test, vi } from "vitest";
import { beep, chime, resetSound, soundOn, soundSupported, turnOnSound } from "./alarmSound";
import { FakeAudioContext } from "./test/fakeAudio";

afterEach(() => {
  resetSound();
  FakeAudioContext.last = null;
  vi.unstubAllGlobals();
});

test("without Web Audio nothing plays and nothing breaks", () => {
  vi.stubGlobal("AudioContext", undefined);

  expect(soundSupported()).toBe(false);
  expect(turnOnSound()).toBe(false);
  expect(() => beep()).not.toThrow();
  expect(soundOn()).toBe(false);
});

test("no beep before the sound is turned on", () => {
  vi.stubGlobal("AudioContext", FakeAudioContext);

  beep();

  expect(FakeAudioContext.last).toBeNull(); // no audio was even started
  expect(soundOn()).toBe(false);
});

test("turning the sound on wakes the audio and each beep is two tones", () => {
  vi.stubGlobal("AudioContext", FakeAudioContext);

  expect(turnOnSound()).toBe(true);
  beep();

  const audio = FakeAudioContext.last!;
  expect(audio.state).toBe("running");
  expect(soundOn()).toBe(true);
  expect(audio.tones).toEqual([880, 660]);
});

test("a new message has its own rising chime, silent until sound is allowed", () => {
  vi.stubGlobal("AudioContext", FakeAudioContext);
  chime();
  expect(FakeAudioContext.last).toBeNull();

  turnOnSound();
  chime();

  expect(FakeAudioContext.last!.tones).toEqual([660, 880]);
});
