import vm from 'node:vm';
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
class KeyboardEvent extends Event {
  constructor(type, props) { super(type, {cancelable:true, bubbles:props.bubbles}); for (const name of ['key','code','keyCode','which']) this[name]=props[name]; }
  getModifierState() { return false; }
}
const window = new EventTarget();
vm.runInNewContext(readFileSync(new URL('../desktop/interaction.js', import.meta.url), 'utf8'), {window, KeyboardEvent});
const bridge = window.AfterDarkInteraction, seen = [], releases = [];
window.addEventListener('keydown', event => seen.push([event.key,event.getModifierState('CapsLock')]));
window.addEventListener('keyup', event => releases.push([event.key,event.getModifierState('CapsLock')]));
const key = (name,code=name) => window.dispatchEvent(new KeyboardEvent('keydown',{key:name,code,keyCode:0}));
bridge.configure({enabled:true,kind:'toggle'});
key('CapsLock'); assert.equal(seen.length,0);
bridge.setActive(true); assert.deepEqual(seen,[['CapsLock',true]]);
key('ArrowRight'); assert.deepEqual(seen.at(-1),['ArrowRight',true]);
bridge.setActive(false); assert.deepEqual(seen.at(-1),['CapsLock',false]);
assert.ok(releases.some(event=>event[0]==='ArrowRight' && !event[1]));
bridge.configure({enabled:true,kind:'action'}); const before=seen.length;
bridge.setActive(true); bridge.setActive(false); assert.equal(seen.length,before+1);
bridge.configure({enabled:false,kind:'toggle'}); bridge.setActive(true); assert.equal(bridge.active,false);
bridge.configure({enabled:true,kind:'direct'}); bridge.setActive(true); key('ArrowLeft');
assert.deepEqual(seen.at(-1),['ArrowLeft',true]);
console.log('ok — remapped activation, virtual Caps Lock, game controls, held-key release and inactive hosts');
