// Exercise lock lifecycle with Shell's authentication surface deliberately absent.
// Any attempt to unlock, reparent windows, or change modal grabs will fail.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
let source = readFileSync(new URL('../../gnome/extension/extension.js', import.meta.url), 'utf8');
source = source.replace(/^import .*;\n/gm, '').replace('export default class AfterDarkLock', 'globalThis.AfterDarkLock = class AfterDarkLock');
let data = {showOnLock: true, allMonitors: true};
let started = 0, stopped = 0, wakes = 0, now = 1000000;
let pending;
let missing = false;
const actors = [];
const signals = {connect: () => 1, disconnect() {}};
const shield = {...signals, locked: false, active: true, _becameActiveId: 1,
    _dialog: {_backgroundGroup: {add_child: actor => actors.push(actor)}},
    _wakeUpScreen() { wakes++; }};
const primary = {x: 0, y: 0, width: 1920, height: 1080};
const Main = {screenShield: shield, sessionMode: {isGreeter: false},
    layoutManager: {...signals, primaryMonitor: primary, monitors: [primary, {...primary, x: 1920}]}};
const GLib = {get_monotonic_time: () => now, get_user_runtime_dir: () => '/tmp',
    dir_make_tmp: () => '/tmp/after-dark-test', file_set_contents() {}, source_remove() {}, timeout_add: () => 1,
    file_get_contents: () => [true, new TextEncoder().encode(JSON.stringify({renderer: '/app/renderer.py', config: '/config'}))]};
const Gio = {SubprocessFlags: {}, IOErrorEnum: {NOT_FOUND: 1},
    File: {new_for_path: path => ({query_exists: () => true, delete() {},
        load_contents: () => [true, new TextEncoder().encode(JSON.stringify(data))],
        load_contents_async: (_cancel, done) => {pending = () => done({load_contents_finish() {
            if (missing) throw {matches: () => true};
            return [true, new Uint8Array([1]), 'frame-' + now];
        }}, null);}})},
    Subprocess: {new: argv => {
        started++;
        assert.equal(argv[0], 'python3');
        return {send_signal: signal => {assert.equal(signal, 15); stopped++;},
            wait_async: (_c, done) => done({wait_finish() {}}, null)};
    }}};
const sandbox = {console, TextDecoder, Main, GLib, Gio,
    Extension: class {constructor() {this.path = '/extension';}},
    St: {ImageContent: class {set_bytes() {}}, Widget: class {constructor(options) {Object.assign(this, options);} connect() {} destroy() {this.dead = true;}
        set_content(content) {this.content = content;} show() {this.visible = true;}}},
    GdkPixbuf: {PixbufLoader: {new_with_type: () => ({write() {}, close() {},
        get_pixbuf: () => ({width: 960, height: 540, rowstride: 3840, has_alpha: true, read_pixel_bytes: () => []})})}},
    Clutter: {Image: class {set_data() {}}}, Cogl: {PixelFormat: {}}};
vm.runInNewContext(source, sandbox);
const extension = new sandbox.AfterDarkLock();
extension.enable();
assert.equal(started, 0, 'Never spawn an overlay in an unlocked session');
shield.locked = true;
extension._sync();
assert.equal(started, 1);
assert.equal(extension._actors.length, 2);
assert.ok(actors.every(actor => !actor.reactive && !actor.visible));
extension._frame(); pending();
assert.equal(wakes, 1);
assert.ok(actors.every(actor => actor.visible));
assert.equal(shield.locked, true, 'Showing a frame must not unlock the session');
now += 100000;
extension._frame(); pending();
assert.equal(wakes, 1, 'Do not repeatedly wake the display or defeat its power timer');
// A frame callback arriving after unlock cannot paint or wake the display.
extension._frame();
shield.locked = false;
extension._sync(); pending();
assert.equal(stopped, 1);
assert.equal(wakes, 1);
assert.ok(actors.every(actor => actor.dead));
data.showOnLock = false;
extension._readSettings(); shield.locked = true; extension._sync();
assert.equal(started, 1, 'Off restores stock behavior');
data.showOnLock = true; data.allMonitors = false;
extension._readSettings(); extension._sync();
assert.equal(started, 2); assert.equal(extension._actors.length, 1);
missing = true;
extension._frame(); pending();
now += 16000000;
extension._frame();
assert.equal(stopped, 2, 'A failed renderer restores the native background');
extension._sync(); assert.equal(started, 2, 'Do not restart a failing renderer every tick');
extension.disable();
console.log('ok — lock-only frames, native authentication retained, off/default, monitor selection, stale callbacks and renderer failure');
