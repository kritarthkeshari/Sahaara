// A stand-in for the browser's AudioContext (jsdom has no Web Audio). It
// records the tones played, so tests can check that the SOS alarm beeps.
export class FakeAudioContext {
  static last: FakeAudioContext | null = null;
  state: AudioContextState = "suspended";
  currentTime = 0;
  destination = {};
  tones: number[] = [];

  constructor() {
    FakeAudioContext.last = this;
  }

  resume() {
    this.state = "running";
    return Promise.resolve();
  }

  createOscillator() {
    const tones = this.tones;
    return {
      type: "sine",
      frequency: { value: 0 },
      connect() {},
      start() { tones.push(this.frequency.value); },
      stop() {},
    };
  }

  createGain() {
    return { gain: { value: 1 }, connect() {} };
  }
}
