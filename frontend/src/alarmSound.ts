// The app's sounds, made with the Web Audio API (no audio file needed): the SOS alarm
// and the soft chime for a new chat message.
//
// Browsers only let a page play sound after the person has clicked or pressed
// a key on it, so turnOnSound() has to run inside a click or key handler.
// Where there's no Web Audio (very old browsers, the test environment) these
// functions quietly do nothing.

let context: AudioContext | null = null;

export function soundSupported(): boolean {
  return typeof AudioContext === "function";
}

// Call from a click or key press. Returns true when the app can make sound.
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
  play([880, 660], "square", 0.15);
}

// A new chat message: two soft rising tones, nothing like the alarm.
export function chime(): void {
  play([660, 880], "sine", 0.08);
}

function play(frequencies: number[], shape: OscillatorType, loudness: number): void {
  if (!context || context.state === "closed") return;
  const start = context.currentTime;
  frequencies.forEach((frequency, i) => {
    const tone = context!.createOscillator();
    const volume = context!.createGain();
    tone.type = shape;
    tone.frequency.value = frequency;
    volume.gain.value = loudness;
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
