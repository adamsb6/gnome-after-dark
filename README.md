# GNOME After Dark

Classic After Dark screensavers for GNOME, with native GTK 4/libadwaita preferences, offline WebKit playback and automatic idle activation on Wayland.

Adapted from [omarchy-after-dark](https://github.com/adamsb6/omarchy-after-dark), retaining its history and collection: **127 savers and 349 controls**, including the 16 Star Trek Edition ports. Earlier preservation work comes from [Vortitron](https://github.com/Vortitron/after-dark) and [Bryan Braun](https://github.com/bryanbraun/after-dark-css).

![Native GNOME preferences](docs/gnome-preferences.png)

## Install

Requires Python 3.10+, PyGObject, GTK 4.12+, libadwaita 1.4+ and WebKitGTK 6.0 (2.42+). Idle playback needs no Shell extension. Showing animations on lock additionally uses the bundled GNOME Shell extension, Mutter’s headless compositor and `dbus-run-session`. No compilation is required.

Fedora:

```sh
sudo dnf install python3-gobject gtk4 libadwaita webkitgtk6.0 mutter dbus-daemon
```

Ubuntu 24.04+ / Debian with current GNOME:

```sh
sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1 gir1.2-webkit-6.0 mutter dbus-daemon
```

Arch:

```sh
sudo pacman -S python-gobject gtk4 libadwaita webkitgtk-6.0
```

Then:

```sh
git clone https://github.com/adamsb6/gnome-after-dark.git
cd gnome-after-dark
./bin/install --enable
~/.local/bin/gnome-after-dark daemon
```

The last command starts the service in the current login (run it in a background terminal with `&` if preferred). The installer adds GNOME login autostart with `--enable`; future logins start it automatically. Open **After Dark** in the application launcher to choose a saver and preview it. Settings changes require **Apply**. Defaults: Flying Toasters, muted, all monitors, automatic activation follows GNOME’s screen-lock timeout.

For manual playback only, run `./bin/install` without `--enable`. `--autostart` installs login startup without changing the saved idle preference. The installation is per-user under `~/.local`, and never requires root. Update with `git pull`, stop the running application with `gnome-after-dark quit`, reinstall, then restart the daemon.

Run directly from a checkout with `./bin/gnome-after-dark open` or `./bin/gnome-after-dark launch`.

## GNOME idle and locking behavior

GNOME owns the only automatic timeout: **Blank Screen** plus **Automatic Screen Lock Delay**, under Settings → Privacy & Security → Screen Lock. After Dark reads those settings directly, including changes made while it is running. Automatic activation requests GNOME locking; the animation appears only after Shell confirms the session is locked. If automatic locking or blanking is disabled, no automatic unlocked saver is shown. The legacy `idleSeconds` field is retained for settings compatibility but no longer controls activation. Manual previews remain unlocked.

The service checks Mutter's idle counter every two seconds and respects GNOME SessionManager idle inhibitors (video playback, presentations, Caffeine, etc.). The settings window reports when another application is keeping the session awake. During manual previews, keyboard input, pointer movement, clicks, scrolling or touch dismiss all player windows. Mutter's global user-active watch also dismisses playback when input goes to another window. Monitor changes, locking, suspend and a renderer crash stop playback. GNOME shortcuts remain available.

**Show on lock is enabled by default**, including when upgrading existing settings. It is independent of **Start when idle**. Turn it off in After Dark’s settings to restore GNOME’s normal lock background and immediate blanking.

The installer also installs/enables `gnome-after-dark@adamsb6.github.io`. On its first installation, log out and back in if GNOME has not discovered it yet. Globally disabled Shell extensions must be enabled for this feature to work.

While locked, a separate renderer runs the selected animation in a private headless compositor. The extension displays only its image frames and hides the clock, notifications and password controls until a key press, click, scroll or touch. That first input stops playback and reaches GNOME’s normal unlock handler; the session stays locked until authentication succeeds. It never displays application windows or captures your real desktop. Lock playback is silent and capped at 10 frames/second. Each selected monitor gets its own renderer at native pixel dimensions and aspect ratio, including monitor scaling. Rendering uses software graphics; large or multiple displays may increase CPU use. Frames are limited to 32 megapixels per monitor; unsupported sizes fall back to the normal lock screen. GNOME keeps its authentication and modal input handling. A successful first frame wakes the lock display once; subsequent display-power and suspend behavior remains controlled by GNOME. There may be a short blank interval while the private renderer starts.

Disabling the option, unlocking, disabling the extension or a stalled renderer removes the animation and restores the normal background. The private renderer has a consumer lease so it also exits if Shell crashes. If the renderer cannot start, the ordinary GNOME lock screen remains in place.

Manual all-monitor playback creates one fullscreen window per connected GDK monitor. With that option off, preview uses the preferences window's monitor; a command-line launch without a preferences window uses the first monitor GNOME reports. Shuffle selects one decoded saver for the whole launch. Only the first output plays audio. Live previews are always silent.

Desktop-effect savers use the upstream demo desktop. Real desktop screenshots, Omarchy lock overlays, custom sound-folder imports and the upstream interactive game mode are not part of this port. Each key dismisses fullscreen playback. Original module fidelity limitations still apply; see the preserved upstream documentation in `docs/`.

## Settings and commands

```sh
gnome-after-dark open
gnome-after-dark launch --module toasters
gnome-after-dark stop
gnome-after-dark daemon
gnome-after-dark quit
gnome-after-dark list --json
gnome-after-dark settings --json
gnome-after-dark check --json
```

Settings live in `$XDG_CONFIG_HOME/gnome-after-dark/settings.json` (normally `~/.config/gnome-after-dark/settings.json`). To edit programmatically, read the full object, preserve its fields and pass the updated JSON to `gnome-after-dark set --json` on stdin. A running daemon reloads valid changes within two seconds. Invalid settings are reported without overwriting them. `--config /path/settings.json` gives a separate settings file and application instance for development.

No network service is exposed. Pages, artwork, fonts and audio use a restricted local URI scheme; HTTP(S) resources and external navigation are blocked. Browser storage is ephemeral. The application's settings file is written atomically with user-only permissions.

To remove the application, preserving settings:

```sh
gnome-after-dark quit
./bin/install --uninstall
```

## Compatibility and development

Idle playback targets GNOME 45 and newer using GTK/WebKit and GNOME D-Bus interfaces. The optional lock-display extension uses Shell’s private lock-background and wake-up interfaces, so it needs verification on each Shell release. Metadata lists GNOME 45–51 compatibility targets; this is not a claim that lock playback has been tested on all of them. Tested locally on **Fedora 44, GNOME Shell 50.4, GTK 4.22.4, libadwaita 1.9.3 and WebKitGTK 2.52.5, on Wayland**. Other GNOME releases are compatibility targets, not claims of local testing. Diagnostics reports the interfaces available on your session.

```sh
./bin/build                 # syntax and catalog validation; requires Node.js
./bin/test                  # model tests and upstream animation regressions
./bin/test-gui              # real GTK/WebKit preferences and fullscreen smoke test
python3 tests/gnome/render_catalog.py  # render the entire collection
python3 tests/gnome/idle_smoke.py      # real GNOME idle/inhibitor/activity test
```

GUI tests open temporary windows and use isolated settings. The idle test takes about 30 seconds; avoid input while it runs. It captures lock requests rather than locking your actual session. It briefly moves a virtual pointer one pixel and back through Mutter to test actual activity notification, and releases its test inhibitor on completion. No test changes GNOME's saved settings. Test screenshots/results are written under `/tmp/gnome-after-dark-*` by default.

The CI workflow tests the native runtime on Ubuntu 24.04, using a D-Bus fixture for GNOME services in its Xvfb GUI job. The live idle test is separate and requires an actual GNOME session. See [the adaptation plan](gnome/PLAN.md) and [test evidence](docs/gnome-testing.md).

The old Qt/Omarchy source and its documentation remain as reference; the default `bin/build`, `bin/install`, `bin/test` and `bin/test-gui` commands now target GNOME. The former scripts are retained with `-omarchy` suffixes.

## Credits and licensing

Code is MIT; see [LICENSE](LICENSE). Original After Dark and Star Trek artwork, audio, fonts and other assets retain their original copyright treatment; see [NOTICE](NOTICE). This project's code license grants no rights to those assets.
