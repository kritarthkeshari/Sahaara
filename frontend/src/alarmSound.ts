// The SOS alarm's sound, made with the Web Audio API (no audio file needed).
//
// Browsers only let a page play sound after the person has clicked or pressed
// a key on it, so turnOnSound() has to run inside a click or key handler.
// Where there's no Web Audio (very old browsers, the test environment) these
// functions quietly do nothing.

let context: AudioContext | null = null;

export function soundSupported(): boolean {
  return typeof AudioContext === "function";
}

// Call from a click or key press. Returns true when the alarm can make sound.
export function turnOnSound(): boolean {
  if (!soundSupported()) return false;
  context ??= new AudioContext();
  if (context.state === "suspended") void context.resume();
  return true;
}

// True once sound was turned on in this page (it stays on until a reload).
export function soundOn(): boolean {
  return context !== null && context.state === "running";
}

// One alarm beep: a high tone then a low one, about half a second in all.
export function beep(): void {
  if (!context || context.state === "closed") return;
  const start = context.currentTime;
  [880, 660].forEach((frequency, i) => {
    const tone = context!.createOscillator();
    const volume = context!.createGain();
    tone.type = "square";
    tone.frequency.value = frequency;
    volume.gain.value = 0.15;
    tone.connect(volume);
    volume.connect(context!.destination);
    tone.start(start + i * 0.25);
    tone.stop(start + i * 0.25 + 0.2);
  });
}

// Tests only: forget the audio context between tests.
export function resetSound(): void {
  context = null;
}
