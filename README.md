![After Dark settings and live preview](docs/screenshot.png)

# Omarchy After Dark

Classic After Dark screensavers in a native Qt Quick settings window, with offline
playback and an Omarchy shell widget. Forked from
[Vortitron's browser preservation](https://github.com/Vortitron/after-dark), itself
based on [Bryan Braun's CSS recreations](https://github.com/bryanbraun/after-dark-css).

Includes 99 upstream decoded/reconstructed modules, 16 Star Trek Edition translations
and 12 CSS variants, with 349 module controls. The Star Trek ports have been checked
against recordings of all sixteen original modules; see the [reference audit and
remaining fidelity gaps](docs/star-trek-references.md) and [coverage notes](docs/star-trek.md).
Per-module choices persist across sessions.
The settings window provides search, a live preview, fullscreen preview, defaults,
Apply/Revert, shuffle on each start, and all-monitor or focused-monitor playback.

Search uses cached name/edition strings in a native proxy model and updates rows
incrementally. Settings and audio metadata stay outside the search list. Touchpad
gestures use Qt's native pixel scrolling and momentum without an extra wheel
animation.

## Install on Omarchy

Requires Qt 6.11 or later, Qt WebEngine, Python 3 and an Omarchy Quattro shell.

```sh
omarchy pkg add base-devel qt6-webengine qt6-declarative qt6-wayland nodejs
git clone https://github.com/adamsb6/omarchy-after-dark.git
cd omarchy-after-dark
./bin/install
omarchy-after-dark open
```

`bin/install` builds an Arch package and installs the companion application, local
collection, launcher entry and icon. The package does not change your idle timers.
Open **After Dark** in the application launcher, choose a module, and enable
**Override Omarchy screensaver**. The switch shows the actual override state; turning
it off restores Omarchy. Set **Start after** in minutes in the same window
(fractional minutes such as 2.5 are supported; 0 disables the screensaver). The
override and timeout apply immediately; module and privacy choices use Apply.

For the optional bar button:

```sh
omarchy plugin add https://github.com/adamsb6/omarchy-after-dark.git --enable
```

Left-click opens a compact themed popout with an alphabetical, searchable screensaver
picker, a launch button, and a button for the full application. Right-click starts
the saved screensaver immediately. Launching a selection from the popout explicitly
uses that module, even when idle playback uses shuffle.
The companion package must be installed first; the shell plugin never builds code
or installs packages in the background.

## Playback and idle behavior

Keyboard input, clicks, scrolling, touch, or mouse movement dismiss fullscreen playback.
Activity on one output dismisses all outputs through a local session-scoped channel.
With **Show screensaver when locked** enabled, idle activation requests and verifies
Omarchy's native secure lock immediately; activity reveals authentication instead
of the desktop. Fullscreen previews and manual tray launches stay unlocked. With
the lock override off, Omarchy's separate screensaver and lock timers apply.
Shuffle chooses one decoded module for the whole launch, retaining each module's
saved options. With **All monitors** off, playback uses the focused monitor.

The integration copies the currently installed `omarchy.idle` plugin into
`~/.config/omarchy/plugins/io.github.adamsb6.after-dark-idle/`, retaining its idle
and lock timers, inhibitor handling and stay-awake behavior. It replaces the
screensaver launch command and recreates the idle monitor when its timeout changes,
working around lost idle notifications in the installed Quickshell version. No packaged Omarchy files are edited. The player uses
Omarchy's screensaver app ID so the normal lock command terminates it.

After an Omarchy update, run `omarchy-after-dark integration enable` to refresh the
idle clone from the new installed service. The installer refuses an unfamiliar launcher implementation
and leaves existing files intact. It also refuses to replace another enabled idle
clone. Idle integration preserves Omarchy's authentication. The optional lock overlay is described below.


**Show screensaver when locked** enables a separate user-owned clone of the native
lock service. It locks immediately with Omarchy's existing session-lock and PAM
logic, displays frames from an isolated browser renderer inside the secure lock
surface, and consumes the first activity before revealing the password prompt.
The lock shortcut needs no rebinding. No browser engine is loaded into the shell.
The renderer matches the lock surface's resolution and display scale, sending
lossless PNG frames at up to 30 fps. Double buffering keeps the previous frame
visible until its replacement finishes decoding; slow displays request frames
as they become ready instead of accumulating a playback queue.
Canvas backing stores also follow scale-only changes, including fractional scale
negotiation during startup. Locked playback takes its initial geometry from
Hyprland's monitor mode and rotation rather than a surface awaiting configuration.
A capture that cannot finish before the compositor locks falls back to the demo
desktop, without delaying locking or retaining an older capture.
A renderer failure reveals the native prompt; it never unlocks the session. Turn
the switch off while unlocked to restore the stock lock service. The native lock's
automatic display blanking resumes after the animation is dismissed.

After upgrading the companion package, refresh an existing lock clone with
`omarchy-after-dark integration lock-enable`, then run `omarchy restart shell`
while unlocked. Omarchy deliberately retains its lock service during plugin
hot reloads, so replacing the files alone does not activate updated display code.

## Settings and automation

Settings are saved atomically to `$XDG_CONFIG_HOME/omarchy-after-dark/settings.json`
(or `~/.config/omarchy-after-dark/settings.json`). Closing with unapplied edits asks
before discarding them; Revert discards the current draft. Malformed or unsupported
settings files are reported and never overwritten automatically.

```sh
omarchy-after-dark list --json
omarchy-after-dark settings --json
omarchy-after-dark check --json
omarchy-after-dark launch --force
omarchy-after-dark integration status --json
omarchy-after-dark skill install
```

To edit programmatically, read settings, preserve unrelated fields, then send the
complete JSON on stdin to `omarchy-after-dark set --json`. Values are validated
against the shared module catalog. `--config FILE` and `--assets DIRECTORY` permit
isolated configuration and development without changing the live setup.

| Shortcut | Action |
| --- | --- |
| Ctrl+S | Apply the draft |
| Ctrl+Z | Revert all unapplied changes |
| Ctrl+P | Fullscreen preview of the draft |
| Q | Quit, with an unsaved-changes prompt |
| ? | Show keyboard shortcuts |

The window follows Omarchy's accent, rounding and language. English and Danish UI
catalogs ship initially; module labels and choices retain their upstream wording.

## Development

```sh
./bin/build
./bin/test
./bin/test-gui
./build/omarchy-after-dark open
```

`bin/test` covers every catalog default and choice, persistence, validation, explicit
false values, URL encoding, content containment, theme/translation fallbacks, the
idle-service adapter and audio bus, plus upstream animation tests. `bin/test-gui`
drives the actual native search, module selection, dropdown, Apply and live language
switch offscreen. It requires a host capable of running Chromium's sandbox.

The C++ backend owns configuration and processes; QML owns the settings window.
Qt WebEngine reads packaged files through a private `afterdark://bundle/` handler.
No HTTP server is needed, and external network requests are blocked. Content files
remain outside the binary for straightforward upstream updates.

`desktop/catalog.json` is generated from upstream's `SAVERS` / `OPTIONS` definitions
in `index.html`, including original labels, choices and page defaults. After an
upstream update, run `node desktop/catalog.mjs` and review the diff. Builds check
that this catalog is current. The original browser collection still runs as before;
its documentation is preserved in [docs/upstream.md](docs/upstream.md).

## Compatibility and later phases

The desktop version preserves upstream's current implementations. This is not a
claim that every setting or behavior in every original commercial release has been
recreated exactly. Some upstream controls approximate original sliders. **Use my real screen for desktop
effects** is off by default. With it enabled, fullscreen effects use a one-shot
capture of each actual output. Captures are sent through a private one-shot Unix
socket, stay in memory, and are discarded with the session. The small settings
preview continues to use the demo desktop. Capturing may show sensitive content
until the animation is dismissed.
**Interactive key** defaults to Caps Lock and is remappable to a single key such
as F10. Press it to enter or leave interactive mode on supported savers; Esc
always exits. Caps Lock can remain remapped to Control. While interactive mode is
off, activity dismisses all outputs. Lock overlays stay noninteractive.

Original audio is now opt-in through **Play original audio** and Volume. Playback coverage includes 36 entries, with 729 distinct imported assets available
for playback and further cue restoration. The settings thumbnail stays silent and one fullscreen output
owns audio. See [docs/audio.md](docs/audio.md) for playback coverage, reproducible
extraction, remaining 10th Anniversary sources and the imported Totally Twisted library.

## Remove

Restore the stock idle service before uninstalling the companion package:

```sh
omarchy-after-dark integration lock-disable
omarchy-after-dark integration disable
omarchy plugin remove io.github.adamsb6.after-dark-lock
omarchy plugin remove io.github.adamsb6.after-dark-idle
# If you installed the optional bar button:
omarchy plugin remove io.github.adamsb6.after-dark
omarchy pkg remove omarchy-after-dark
```

Saved module settings are retained.

## Licensing

Code is MIT; original Berkeley Systems artwork and audio keep upstream's separate copyright
treatment. See [LICENSE](LICENSE), [NOTICE](NOTICE), the original notices alongside
assets, and [upstream's license explanation](docs/upstream.md#license).
