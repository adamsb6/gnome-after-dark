import vm from 'node:vm';
import {readFileSync, existsSync} from 'node:fs';
import assert from 'node:assert/strict';
const code = readFileSync(new URL('../desktop/audio.js', import.meta.url), 'utf8');
const voices = [], listeners = {}, gains = [];
let fetches = 0, resolveFetch;
class AudioContext {
  currentTime = 0;
  destination = {};
  createGain() { const gain = {gain: {}, connect() {}}; gains.push(gain); return gain; }
  createBufferSource() {
    const source = {connect() {}, disconnect() {}, start() {this.played = true;}, stop() {this.stopped = true;}};
    voices.push(source); return source;
  }
  async resume() {}
  async decodeAudioData(bytes) { return bytes; }
}
const window = {AudioContext, addEventListener: (name, fn) => listeners[name] = fn};
const document = {baseURI: 'afterdark://bundle/all/gravity.html?sound=yes', hidden: false,
  addEventListener: (name, fn) => listeners[name] = fn};
vm.runInNewContext(code, {window, document, console, location: new URL(document.baseURI), URL,
  fetch: async () => { fetches++; if (resolveFetch) await new Promise(resolveFetch); return {ok:true, arrayBuffer:async()=>new ArrayBuffer(1)}; }});
const bus = window.AfterDarkAudio;
const manifest = {cues: {song: {src: '../audio/song.ogg', loop: true, duration: 2}}};
bus.register(manifest);
assert.equal(await bus.play('song'), false);
bus.configure({enabled: true, muted: false, volume: 0.4});
assert.equal(await bus.play('song'), true);
assert.equal(gains[0].gain.value, 0.4); assert.equal(voices[0].loop, true);
bus.advance(0.2);
assert.equal(await bus.effect('song'), true);
assert.equal(await bus.effect('song'), false); // Collisions cannot flood the mixer.
assert.equal(fetches, 1); // Repeated effects share the decoded buffer.
assert.equal(bus.status().active, 2);
bus.configure({enabled: false, muted: false});
assert.equal(voices[0].stopped, true); assert.equal(bus.status().active, 0);
assert.equal(await bus.play('song'), false);
bus.configure({enabled: true, muted: false, volume: 1}); await bus.play('song');
listeners.pagehide(); assert.equal(voices.at(-1).stopped, true);
assert.throws(() => bus.register({cues: {remote: {src: 'afterdark://elsewhere/song.ogg'}}}));
assert.throws(() => bus.register({cues: {remote: {src: 'https://elsewhere/song.ogg'}}}));
bus.register(manifest); let release;
resolveFetch = resolve => release = resolve;
const pending = bus.play('song');
await new Promise(resolve => setImmediate(resolve));
bus.stopAll(); release(); assert.equal(await pending, false); resolveFetch = null;
bus.register({...manifest, moduleId:'points', cues:{'3dminor':manifest.cues.song}});
document.baseURI = 'afterdark://bundle/all/points.html?music=never';
bus.start({getAttribute:()=>null}); await new Promise(resolve => setImmediate(resolve));
assert.equal(bus.status().active, 0);
document.baseURI = 'afterdark://bundle/all/points.html?music=1%20min.';
bus.start({getAttribute:()=>null}); await new Promise(resolve => setImmediate(resolve));
assert.equal(bus.status().active, 1); bus.advance(60.1); assert.equal(bus.status().active, 0);
bus.register({...manifest, moduleId: 'ratrace'});
document.baseURI = 'afterdark://bundle/all/ratrace.html?music=once';
bus.start({getAttribute:()=>null});
assert.equal(await bus.music('song', {loop: false}), true);
bus.stop('song');
assert.equal(await bus.music('song', {loop: false}), false);
bus.register(manifest);
document.baseURI = 'afterdark://bundle/all/gravity.html?sound=no';
assert.equal(await bus.effect('song'), false); // Even setup-time effects honor opt-out.
document.baseURI = 'afterdark://bundle/all/gravity.html?sound=yes';
const interrupted = bus.effect('song'); bus.stop('song');
assert.equal(await interrupted, false); // Stopping a cue cancels queued overlapping copies too.
const assets = JSON.parse(readFileSync(new URL('../desktop/audio-manifests.json', import.meta.url))).modules;
for (const module of Object.values(assets)) for (const cue of Object.values(module.cues)) {
  assert.ok(existsSync(new URL('../all/' + cue.src, import.meta.url)), cue.src);
  assert.ok(cue.duration > 0); assert.match(cue.sha256, /^[a-f0-9]{64}$/);
}
AudioContext.prototype.decodeAudioData = async () => ({length: 20000000, numberOfChannels: 2});
bus.register(manifest); bus.configure({enabled: true, muted: false, volume: 0});
assert.equal(await bus.play('song'), true);
assert.equal(bus.status().active, 1);
assert.equal(bus.status().decoded, 0, 'A track larger than the cache budget must not remain cached');
assert.equal(bus.status().cacheBytes, 0);
bus.stopAll();
console.log('ok — ownership, mute, overlap, bounded buffer cache, cancellation, local assets and music duration');
