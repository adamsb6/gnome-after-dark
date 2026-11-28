import vm from 'node:vm';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';

const events = {}, frames = [], transforms = [];
const window = {
  devicePixelRatio: 1,
  addEventListener: (name, fn) => events[name] = fn,
  removeEventListener: name => delete events[name],
  requestAnimationFrame: fn => (frames.push(fn), frames.length),
  cancelAnimationFrame() {}
};
const canvas = {style: {}, getContext: () => ({setTransform: (...args) => transforms.push(args)})};
const document = {createElement: () => canvas};
vm.runInNewContext(readFileSync(new URL('../all/ad.js', import.meta.url), 'utf8'), {window, document, console});
const host = {clientWidth: 1800, clientHeight: 1200, appendChild() {}};
const screen = new window.AfterDark.Screen(host);
let resized = 0;
screen.onresize = () => resized++;
screen.run(() => {
  assert.equal(canvas.width, Math.round(host.clientWidth * window.devicePixelRatio));
  assert.equal(canvas.height, Math.round(host.clientHeight * window.devicePixelRatio));
});
assert.equal(canvas.width, 1800);
for (const scale of [1.6, 2, 1, 1.6]) {
  window.devicePixelRatio = scale;
  // No resize event accompanies this scale-only change.
  frames.shift()(1000);
  assert.equal(transforms.at(-1)[0], scale);
  assert.equal(screen.width, 1800);
  assert.equal(screen.height, 1200);
}
assert.equal(resized, 4);
frames.shift()(1016);
assert.equal(resized, 4, 'An unchanged scale must not reset the animation every frame');
host.clientWidth = 1200; host.clientHeight = 1800;
events.resize(); frames.shift()(1032);
assert.equal(canvas.width, 1920); assert.equal(canvas.height, 2880);
screen.stop(); assert.equal(events.resize, undefined);
console.log('ok — native canvas pixels follow late fractional scaling, scale-only changes and viewport rotation');
