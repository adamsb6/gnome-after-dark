import vm from 'node:vm';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';

const voices = [], listeners = {};
class Audio {
  constructor(src) { this.src = src; voices.push(this); }
  async play() { this.played = true; }
  pause() { this.paused = true; }
}
const window = {addEventListener: (name, fn) => listeners[name] = fn};
const document = {baseURI: 'https://bundle.invalid/all/toasters.html', hidden: false,
  addEventListener: (name, fn) => listeners[name] = fn};
vm.runInNewContext(readFileSync(new URL('../desktop/audio.js', import.meta.url), 'utf8'),
  {window, document, location: new URL(document.baseURI), URL, Audio});
const bus = window.AfterDarkAudio;
bus.register({cues: {song: {src: 'audio/song.ogg', loop: true}}});
assert.equal(await bus.play('song'), false);
bus.configure({enabled: true, muted: false, volume: 0.4});
assert.equal(await bus.play('song'), true);
assert.equal(voices[0].volume, 0.4); assert.equal(voices[0].loop, true);
bus.configure({enabled: false, muted: false});
assert.equal(voices[0].paused, true);
assert.equal(await bus.play('song'), false);
bus.configure({enabled: true, muted: false, volume: 1}); await bus.play('song');
listeners.pagehide(); assert.equal(voices[1].paused, true);
assert.throws(() => bus.register({cues: {remote: {src: 'https://elsewhere.invalid/song.ogg'}}}));
console.log('ok — audio ownership, levels, cue playback, cleanup and local assets');
