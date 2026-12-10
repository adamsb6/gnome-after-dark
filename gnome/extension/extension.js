import Cogl from 'gi://Cogl';
import GdkPixbuf from 'gi://GdkPixbuf';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import St from 'gi://St';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';

// Only raster frames are admitted into the lock dialog. Never reparent an
// application window or change Shell's modal grabs, lock state or authentication.
export default class AfterDarkLock extends Extension {
    enable() {
        this._generation = 0;
        this._actors = [];
        this._attempted = false;
        this._busy = false;
        this._readSettings();
        this._lockSignal = Main.screenShield.connect('locked-changed', () => this._sync());
        this._shownSignal = Main.screenShield.connect('lock-screen-shown', () => this._sync());
        this._monitorSignal = Main.layoutManager.connect('monitors-changed', () => {
            this._stop();
            this._attempted = false;
            this._sync();
        });
        this._timer = GLib.timeout_add(GLib.PRIORITY_DEFAULT, 100, () => {
            this._ticks = (this._ticks ?? 0) + 1;
            if (this._ticks % 10 === 0) {
                this._readSettings();
                this._sync();
                if (this._directory)
                    GLib.file_set_contents(`${this._directory}/lease`, 'alive');
            }
            this._frame();
            return GLib.SOURCE_CONTINUE;
        });
        this._sync();
    }

    _readSettings() {
        try {
            const [, bytes] = GLib.file_get_contents(`${this.path}/installation.json`);
            this._installation = JSON.parse(new TextDecoder().decode(bytes));
            const path = this._installation.config;
            const file = Gio.File.new_for_path(path);
            if (!file.query_exists(null)) {
                this._settings = {showOnLock: true, allMonitors: true};
                return;
            }
            const [, contents] = file.load_contents(null);
            if (contents.length > 1024 * 1024)
                throw new Error('Settings file is too large');
            const data = JSON.parse(new TextDecoder().decode(contents));
            this._settings = {...data, showOnLock: data.showOnLock ?? true};
        } catch (error) {
            this._settings = {showOnLock: false};
        }
    }

    _sync() {
        const shield = Main.screenShield;
        if (!shield.locked || Main.sessionMode.isGreeter || this._settings.showOnLock !== true) {
            this._stop();
            this._attempted = false;
            return;
        }
        const group = shield._dialog?._backgroundGroup;
        if (!group || this._attempted)
            return;
        this._attempted = true;
        try {
            const monitors = this._settings.allMonitors === false
                ? [Main.layoutManager.primaryMonitor] : Main.layoutManager.monitors;
            const primary = Main.layoutManager.primaryMonitor;
            if (!primary || !monitors.length)
                return;
            this._directory = GLib.dir_make_tmp('gnome-after-dark-XXXXXX');
            GLib.file_set_contents(`${this._directory}/lease`, 'alive');
            this._actors = monitors.map(monitor => {
                const actor = new St.Widget({reactive: false, style: 'background-color: transparent;',
                    x: monitor.x, y: monitor.y, width: monitor.width, height: monitor.height,
                    visible: false});
                actor.connect('destroy', () => {
                    this._actors = this._actors.filter(item => item !== actor);
                });
                group.add_child(actor);
                return actor;
            });
            const scale = Math.min(1, 960 / primary.width, 960 / primary.height);
            const width = Math.max(160, Math.round(primary.width * scale));
            const height = Math.max(90, Math.round(primary.height * scale));
            this._process = Gio.Subprocess.new(['python3', this._installation.renderer,
                '--config', this._installation.config, '--output', this._directory,
                '--width', String(width), '--height', String(height)],
            Gio.SubprocessFlags.STDOUT_SILENCE | Gio.SubprocessFlags.STDERR_SILENCE);
            this._started = GLib.get_monotonic_time();
            this._lastFrame = this._started;
            this._etag = null;
            this._woken = false;
        } catch (error) {
            console.error(`After Dark lock renderer: ${error}`);
            this._stop();
        }
    }

    _frame() {
        if (!this._directory || this._busy)
            return;
        if (GLib.get_monotonic_time() - this._lastFrame > 15 * 1000000) {
            this._stop(); // Restore the stock background if rendering fails/stalls.
            return;
        }
        const generation = this._generation;
        this._busy = true;
        Gio.File.new_for_path(`${this._directory}/frame.png`).load_contents_async(null, (file, result) => {
            if (generation !== this._generation)
                return;
            this._busy = false;
            try {
                const [, bytes, etag] = file.load_contents_finish(result);
                if (etag === this._etag)
                    return;
                if (bytes.length > 8 * 1024 * 1024)
                    throw new Error('Frame is too large');
                const loader = GdkPixbuf.PixbufLoader.new_with_type('png');
                loader.write(bytes);
                loader.close();
                const pixbuf = loader.get_pixbuf();
                if (pixbuf.width > 1280 || pixbuf.height > 1280)
                    throw new Error('Invalid frame dimensions');
                const image = new St.ImageContent({preferred_width: pixbuf.width,
                    preferred_height: pixbuf.height});
                const context = image.set_bytes.length === 6
                    ? [global.stage.context.get_backend().get_cogl_context()] : [];
                image.set_bytes(...context, pixbuf.read_pixel_bytes(), pixbuf.has_alpha
                    ? Cogl.PixelFormat.RGBA_8888 : Cogl.PixelFormat.RGB_888,
                pixbuf.width, pixbuf.height, pixbuf.rowstride);
                for (const actor of this._actors) {
                    actor.set_content(image);
                    actor.show();
                }
                this._etag = etag;
                this._lastFrame = GLib.get_monotonic_time();
                if (!this._woken && Main.screenShield.locked && Main.screenShield.active) {
                    // Same wake-up path used by mouse motion. Authentication,
                    // LockedHint and the lock dialog remain under Shell's control.
                    if (Main.screenShield._becameActiveId)
                        Main.screenShield._wakeUpScreen();
                    else
                        Main.screenShield.emit('wake-up-screen');
                    this._woken = true;
                }
            } catch (error) {
                if (!error.matches?.(Gio.IOErrorEnum, Gio.IOErrorEnum.NOT_FOUND)) {
                    console.error(`After Dark lock frame: ${error}`);
                    this._stop();
                }
            }
        });
    }

    _stop() {
        this._generation++;
        this._busy = false;
        const actors = this._actors ?? [];
        this._actors = [];
        for (const actor of actors)
            actor.destroy();
        const directory = this._directory;
        const process = this._process;
        this._directory = null;
        this._process = null;
        const clean = () => {
            if (!directory)
                return;
            for (const name of ['frame.png', '.frame.png', 'lease']) {
                try { Gio.File.new_for_path(`${directory}/${name}`).delete(null); } catch {}
            }
            try { Gio.File.new_for_path(directory).delete(null); } catch {}
        };
        if (process) {
            process.send_signal(15);
            process.wait_async(null, (child, result) => {
                try { child.wait_finish(result); } catch {}
                clean();
            });
        } else {
            clean();
        }
    }

    disable() {
        if (this._timer)
            GLib.source_remove(this._timer);
        this._timer = 0;
        Main.screenShield.disconnect(this._lockSignal);
        Main.screenShield.disconnect(this._shownSignal);
        Main.layoutManager.disconnect(this._monitorSignal);
        this._stop();
    }
}
