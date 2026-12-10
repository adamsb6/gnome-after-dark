import vm from 'node:vm';
import {readFileSync, existsSync} from 'node:fs';
import assert from 'node:assert/strict';

const root = new URL('../', import.meta.url);
const readJson = path => JSON.parse(readFileSync(new URL(path, root)));
const catalog = readJson('desktop/extra-modules.json').modules;
const manifests = readJson('desktop/audio-manifests.json').modules;
const inventory = readJson('docs/star-trek-inventory.json').modules;
const numeric = new Set(['fillRect', 'clearRect', 'moveTo', 'lineTo', 'translate', 'scale', 'rotate', 'arc', 'ellipse', 'rect', 'strokeRect']);
function context() {
  return new Proxy({
    measureText: text => ({width: String(text).length * 8}),
    createRadialGradient: () => ({addColorStop() {}}),
    createImageData: (w, h) => ({width: w, height: h, data: new Uint8ClampedArray(w * h * 4)}),
    getImageData: (_x, _y, w, h) => ({width: w, height: h, data: new Uint8ClampedArray(w * h * 4)}),
    drawImage: (image, ...args) => {
      assert.ok(image, 'A missing sprite reached the canvas');
      for (const arg of args) assert.ok(Number.isFinite(arg));
      if (args.length === 8) {
        const [x, y, w, h] = args;
        assert.ok(x >= 0 && y >= 0 && w > 0 && h > 0);
        assert.ok(x + w <= image.width && y + h <= image.height, 'Bitmap-font crop exceeds its recovered atlas');
      }
    }
  }, {get: (target, key) => key in target ? target[key] : (...args) => {
    if (numeric.has(key)) for (const arg of args) if (typeof arg === 'number') assert.ok(Number.isFinite(arg), String(key));
  }});
}
const document = {createElement: () => ({width: 0, height: 0, getContext: () => context()})};
let active;
const requested = new Map();
const audio = {
  catalog() { return Object.entries(active.cues).map(([id, cue]) => ({id, ...cue})); },
  effect(id) {
    assert.ok(Object.hasOwn(active.cues, id), `${active.module.id} requests an absent audio cue: ${id}`);
    if (!requested.has(active.module.id)) requested.set(active.module.id, new Set());
    requested.get(active.module.id).add(id);
    active.playing.set(id, active.sim.t + active.cues[id].duration);
    active.events.push({id, time: active.sim.t});
    return Promise.resolve(true);
  },
  isPlaying(id) { return (active.playing.get(id) || 0) > active.sim.t; },
  status() { return {error: ''}; }
};
const window = {addEventListener() {}, AfterDarkAudio: audio, AfterDark: {
  define() {}, setting: (el, key) => el.settings[key] ?? null, desktop: (w, h) => ({width: w, height: h})
}};
vm.runInNewContext(readFileSync(new URL('all/modules/startrek.js', root), 'utf8'), {window, document, console, Image: function () {}});
assert.equal(catalog.length, 16);
const fixtures = new Map(), uniqueClips = new Set();
for (const module of catalog) {
  assert.ok(existsSync(new URL(module.file, root)));
  const slug = module.id.slice('star-trek-'.length);
  const data = readJson(`all/art/startrek/${slug}/index.json`);
  const settings = Object.fromEntries(module.fields.map(field => [field.name, field.default]));
  assert.deepEqual(data.defaults, settings, `${module.id}: page defaults and native controls diverged`);
  assert.deepEqual(inventory.find(row => row.id === module.id).fields, module.fields);
  for (const field of module.fields) {
    if (field.type === 'boolean') assert.ok(['yes', 'no'].includes(field.default));
    else assert.ok(field.editable || field.values.includes(field.default));
  }
  settings.module = slug;
  const images = Object.fromEntries(Object.entries(data.bitmaps).map(([id, meta]) => {
    const bytes = readFileSync(new URL(`all/art/startrek/${slug}/${meta.file}`, root));
    assert.equal(bytes.subarray(1, 4).toString(), 'PNG');
    assert.equal(bytes.readUInt32BE(16), meta.w); assert.equal(bytes.readUInt32BE(20), meta.h);
    return [id, {width: meta.w, height: meta.h}];
  }));
  for (const font of Object.values(data.fonts || {})) {
    assert.equal(font.offsets.length, 94); assert.equal(font.first, 33); assert.ok(font.space > 0);
    assert.ok(images[font.bitmap]);
    font.offsets.forEach((offset, i) => {
      assert.ok(offset >= 0 && offset < images[font.bitmap].width);
      if (i) assert.ok(offset > font.offsets[i - 1]);
    });
  }
  if (slug === 'communications') assert.equal(Object.keys(data.fonts).length, 6);
  const cues = manifests[module.id]?.cues || {};
  for (const cue of Object.values(cues)) {
    assert.ok(cue.duration > 0 && /^[a-f0-9]{64}$/.test(cue.sha256));
    assert.ok(existsSync(new URL(`all/${cue.src}`, root)));
    uniqueClips.add(cue.src);
  }
  const sim = new window.AfterDarkStarTrek({settings}); sim.loaded(data, images); sim.resize(1024, 768);
  const fixture = {module, slug, data, images, settings, sim, cues, playing: new Map(), events: []};
  fixtures.set(slug, fixture); active = fixture;
  // Cover delayed Klingon visits, redraws, beaming poses and soundtrack cycles.
  for (let frame = 0; frame < 480; frame++) {
    sim.step(0.25, context(), 1024, 768);
    if (frame % 16 === 0) await Promise.resolve();
  }
  if (slug === 'final-exam') {
    assert.equal(sim.questions.length, 224);
    for (const question of sim.questions) {
      assert.equal(question.length, 5); assert.ok(question.every(text => text.trim()));
      assert.equal(new Set(question.slice(1)).size, 4);
    }
    sim.key({key: 'NumLock', getModifierState: () => true, preventDefault() {}});
    assert.equal(sim.interactive, true);
    const answer = sim.answers.indexOf(sim.q[1]);
    sim.key({key: String(answer + 1), preventDefault() {}});
    assert.equal(sim.outcome, 'CORRECT'); assert.equal(sim.score, 1);
    sim.resetQuestion();
    const wrong = (sim.answers.indexOf(sim.q[1]) + 1) % 4;
    sim.key({key: String(wrong + 1), preventDefault() {}});
    assert.equal(sim.outcome, 'WRONG'); assert.equal(sim.score, 1);
    sim.interactive = false; sim.resetQuestion(); sim.questionTime = 21;
    sim.step(0, context(), 1024, 768); assert.equal(sim.outcome, 'ANSWER');
    sim.step(1, context(), 1024, 768); assert.equal(sim.outcome, 'ANSWER');
    sim.step(2.1, context(), 1024, 768); assert.equal(sim.outcome, '');
    settings['show-answer'] = 'no'; sim.questionTime = 21;
    sim.step(0, context(), 1024, 768); assert.equal(sim.outcome, ''); assert.equal(sim.questionTime, 0);
  }
  if (slug === 'planetary-atlas') {
    const before = sim.index; sim.key({key: 'CapsLock'}); assert.equal(sim.index, before + 1);
    assert.equal(data.planets.length, 73); assert.ok(data.planets.every(planet => planet.name.trim()));
    assert.equal(data.planets.filter(planet => planet.description).length, 69);
  }
  if (slug === 'ion-storm') {
    const before = sim.colourOffset || 0; sim.key({key: 'CapsLock'}); assert.equal(sim.colourOffset, before + 37);
  }
}
assert.equal(uniqueClips.size, 72); assert.equal(requested.size, 11);
for (const module of catalog) assert.equal(requested.has(module.id), !!manifests[module.id]);

// Resource identities verified against the original Windows module calls.
// Existence-only checks miss cross-wired sounds because every ID is valid.
const expectedSounds = {
  'final-frontier': ['1005'], 'brain-cells': ['1800'],
  tribbles: ['1600', '1602'], horta: ['1700'],
  'final-exam': ['1000', '1501'], sickbay: ['1201', '1202', '1203', '1204', '1205', '1206']
};
for (const [slug, allowed] of Object.entries(expectedSounds)) {
  const events = fixtures.get(slug).events;
  assert.ok(events.length, `${slug} must exercise its sound events`);
  for (const {id} of events) assert.ok(allowed.includes(id), `${slug} played another module's sound: ${id}`);
}
assert.deepEqual(Object.keys(manifests['star-trek-final-frontier'].cues), ['1005']);
assert.equal(manifests['star-trek-final-frontier'].cues['1005'].sha256,
  '4ea861eee301c1df2d8385a102c806ed0b7fc3205f4b4a3317e3cad3d1dc54d1');

// Original Ion Storm's segment 3:106a starts z at c, stops at squared
// magnitude four and truncates Q16 operands before multiplying. These traces
// distinguish it from z=0 Mandelbrot iteration or an unrelated attractor.
const ion = fixtures.get('ion-storm').sim;
assert.deepEqual(Array.from(ion.ionOrbit(0, 0, 3)), [0, 0, 0, 0, 0, 0]);
assert.deepEqual(Array.from(ion.ionOrbit(-65536, 0, 3)), [0, 0, -65536, 0, 0, 0]);
assert.deepEqual(Array.from(ion.ionOrbit(65536, 0, 8)), [131072, 0]);
assert.deepEqual(Array.from(ion.ionOrbit(131072, 0, 8)), []);
assert.deepEqual(Array.from(ion.ionOrbit(32768, 0, 2)), [49152, 0, 69632, 0]);
assert.ok(ion.ionState.indices.some(index => index > 0), 'Orbit points must reach the indexed display');

// Original globe source rows advance by one. Integer lookup coordinates must
// survive projection without a normalize/multiply round trip losing a row.
const atlas = fixtures.get('planetary-atlas').sim;
const createElement = document.createElement;
try {
  for (const size of [108, 168, 180]) {
    let rendered;
    const ctx = context(); ctx.putImageData = image => { rendered = image; };
    document.createElement = () => ({width: 0, height: 0, getContext: () => ctx});
    const indices = Array.from({length: size * size * 2}, (_, i) => 2 + Math.floor(i / (size * 2)) % 12);
    atlas.makePlanet({renderSize: size, texture: [0, 0, 0, 0, 0, 0, 5002],
      textureMap: {combined: {w: size * 2, h: size, indices}}});
    for (let row = 1; row < size - 1; row++) {
      const expected = atlas.data.palettes['5002'][1 + row % 12];
      const at = (row * size + size / 2) * 4;
      assert.deepEqual(Array.from(rendered.data.slice(at, at + 4)), [...expected, 255], `Original row ${row} of ${size} was resampled`);
    }
  }
} finally { document.createElement = createElement; }

// Single-choice/None controls must survive their string-to-number conversion.
for (const [slug, overrides, check] of [
  ['brain-cells', {'max-cells': 'One'}, sim => assert.equal(sim.people.length, 1)],
  ['space', {ships: 'none', nebulae: 'none'}, sim => assert.equal(sim.people.length, 0)],
  ['horta', {horta: '3', 'red-shirts': '0', fertility: 'Never'}, sim => {assert.equal(sim.people.length, 3); assert.equal(sim.marks.length, 0);}],
  ['tribbles', {reproduce: 'Never', klingon: 'Never'}, sim => assert.equal(sim.people.length, 1)]
]) {
  const fixture = fixtures.get(slug); active = fixture;
  Object.assign(fixture.settings, overrides); fixture.sim.resize(960, 720); fixture.sim.next = 0;
  for (let frame = 0; frame < 120; frame++) fixture.sim.step(0.1, context(), 960, 720);
  check(fixture.sim);
}

// Sounder must wait for the full clip, then apply its delay; library mode excludes Jim.
const sounder = fixtures.get('sounder'); active = sounder;
sounder.settings.delay = '5 sec'; sounder.settings.sounds = 'Star Trek library'; sounder.settings.sequence = 'In Order';
sounder.sim.currentSound = null; sounder.sim.soundPending = false; sounder.sim.next = 0; sounder.sim.soundIndex = 0;
sounder.events.length = 0; sounder.playing.clear();
for (let frame = 0; frame < 600 && sounder.events.length < 3; frame++) {
  sounder.sim.step(0.1, context(), 1024, 768); await Promise.resolve();
}
assert.equal(sounder.events.length, 3);
for (let i = 1; i < sounder.events.length; i++) {
  const previous = sounder.events[i - 1], current = sounder.events[i];
  assert.notEqual(current.id, 'jim');
  assert.ok(current.time - previous.time >= sounder.cues[previous.id].duration + 4.9);
}
console.log('ok — all 16 Star Trek paths, original controls/fonts/quiz/atlas data, valid cues in 11 modules and Sounder clip/delay sequencing');
