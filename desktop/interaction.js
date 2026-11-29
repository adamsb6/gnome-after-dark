/* Original modules see a virtual Caps Lock state, independent of the user's
 * keyboard remapping. Only the unlocked native player can activate this bridge. */
(function (root) {
  'use strict';
  let enabled = false, active = false, kind = '', keyName = 'CapsLock', pressed = new Map();
  const virtualEvents = new WeakSet();
  let activation = 0, delivered = false;
  function ready() {
    if (typeof document === 'undefined') return true;
    const host = Array.from(document.body?.children || []).find(node => node.localName?.startsWith('after-dark-'));
    if (!host?._screen) return false;
    const model = host.saver || host.sim || host.world;
    return !model || !['art','data','score'].some(name => name in model && model[name] === null);
  }
  function activate(ticket, attempt = 0) {
    if (ticket !== activation || !active) return;
    if (!ready()) { if (attempt < 200) root.setTimeout(() => activate(ticket,attempt+1),50); return; }
    delivered = true;
    const name = kind === 'numlock' ? 'NumLock' : 'CapsLock', code = kind === 'numlock' ? 144 : 20;
    key('keydown',name,name,code);key('keyup',name,name,code);
  }
  function key(type, name, code, keyCode) {
    const event = new KeyboardEvent(type, {key: name, code, keyCode, which: keyCode, bubbles: true});
    virtualEvents.add(event); root.dispatchEvent(event);
  }
  function intercept(event) {
    if (!enabled) return;
    if (!virtualEvents.has(event) && (!active || event.key === 'CapsLock' || event.key === 'NumLock')) {
      event.preventDefault(); event.stopImmediatePropagation(); return;
    }
    const original = event.getModifierState.bind(event);
    Object.defineProperty(event, 'getModifierState', {value: name => name === 'CapsLock' || name === 'NumLock' ? active : original(name)});
    if (!virtualEvents.has(event)) {
      if (event.type === 'keydown') pressed.set(event.code, [event.key, event.code, event.keyCode]);
      else pressed.delete(event.code);
    }
  }
  root.addEventListener('keydown', intercept, true);
  root.addEventListener('keyup', intercept, true);
  root.AfterDarkInteraction = Object.freeze({
    configure(value) { enabled = value.enabled === true; kind = value.kind || ''; keyName = value.keyName || 'CapsLock'; },
    setActive(value) {
      if (!enabled || active === !!value) return;
      active = !!value;
      activation++;
      if (!active) { for (const args of pressed.values()) key('keyup', ...args); pressed.clear(); }
      if (kind === 'toggle' || kind === 'numlock' || (kind === 'action' && active)) {
        if (active) { delivered=false; activate(activation); }
        else if (delivered) {
          const name=kind==='numlock'?'NumLock':'CapsLock',code=kind==='numlock'?144:20;
          key('keydown',name,name,code);key('keyup',name,name,code);delivered=false;
        }
      }
    },
    get active() { return active; }, get keyName() { return keyName; }, get available() { return enabled; }
  });
})(window);
