import assert from 'node:assert/strict';

const port = process.argv[2];
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
let target;
for (let i = 0; i < 100; i++) {
  try {
    const targets = await (await fetch(`http://127.0.0.1:${port}/json/list`, {signal: AbortSignal.timeout(1000)})).json();
    target = targets.find(item => item.url.startsWith('afterdark:'));
    if (target) break;
  } catch {}
  await pause(50);
}
assert.ok(target, 'The isolated Qt browser did not start');
const ws = new WebSocket(target.webSocketDebuggerUrl);
await new Promise((resolve, reject) => {
  ws.addEventListener('open', resolve, {once: true});
  ws.addEventListener('error', reject, {once: true});
});
let sequence = 0;
const pending = new Map();
ws.addEventListener('message', event => {
  const message = JSON.parse(event.data);
  if (pending.has(message.id)) {
    pending.get(message.id)(message);
    pending.delete(message.id);
  }
});
async function send(method, params) {
  const response = new Promise(resolve => {
    const id = ++sequence;
    pending.set(id, resolve);
    ws.send(JSON.stringify({id, method, params}));
  });
  let timeout;
  let message;
  try {
    message = await Promise.race([response, new Promise((_, reject) => {
      timeout = setTimeout(() => reject(new Error(`Qt browser did not answer ${method}`)), 6000);
    })]);
  } finally {
    clearTimeout(timeout);
  }
  assert.equal(message.error, undefined);
  return message.result;
}
async function evaluate(expression) {
  const result = await send('Runtime.evaluate', {expression, returnByValue: true});
  assert.equal(result.exceptionDetails, undefined);
  return result.result.value;
}
try {
  let ready = false;
  for (let i = 0; i < 100; i++) {
    ready = await evaluate("!!document.querySelector('after-dark-aqua')?._screen");
    if (ready) break;
    await pause(50);
  }
  assert.ok(ready, 'Aquatic Realm did not finish loading');
  for (const [width, height, deviceScaleFactor] of [[1800, 1200, 1], [1800, 1200, 1.6], [1800, 1200, 2], [1200, 1800, 1.6]]) {
    await send('Emulation.setDeviceMetricsOverride', {width, height, deviceScaleFactor, mobile: false});
    await pause(150);
    const pixels = await evaluate(`JSON.stringify({scale:devicePixelRatio, viewport:[innerWidth,innerHeight],
      canvas:Array.from(document.querySelectorAll('canvas')).map(c=>[c.width,c.height])})`);
    const result = JSON.parse(pixels);
    assert.ok(Math.abs(result.scale - deviceScaleFactor) < 0.001);
    assert.deepEqual(result.viewport, [width, height]);
    assert.deepEqual(result.canvas, [[Math.round(width * deviceScaleFactor), Math.round(height * deviceScaleFactor)]],
      `Canvas kept stale pixels after a scale-only change: ${pixels}`);
  }
  console.log('ok — real Qt WebEngine canvas follows scale-only transitions and rotated geometry at native resolution');
} finally {
  ws.close();
}
