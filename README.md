![After Dark settings and live preview](docs/screenshot.png)

# Omarchy After Dark

Classic After Dark screensavers in a native Qt Quick settings window, with offline
playback and an Omarchy shell widget. Forked from
[Vortitron's browser preservation](https://github.com/Vortitron/after-dark), itself
based on [Bryan Braun's CSS recreations](https://github.com/bryanbraun/after-dark-css).

Includes 99 decoded/reconstructed modules and 12 CSS variants, with all 272 controls
exposed by the upstream browser catalog. Per-module choices persist across sessions.
The settings window provides search, a live preview, fullscreen preview, defaults,
Apply/Revert, shuffle on each start, and all-monitor or focused-monitor playback.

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
Open **After Dark** in the application launcher, choose a module, and click **Use on
idle** to activate the user-owned idle integration. This also applies pending settings.
**Restore Omarchy** switches back to the original idle service.

For the optional bar button:

```sh
omarchy plugin add https://github.com/adamsb6/omarchy-after-dark.git --enable
```

Left-click opens settings. Right-click starts the saved screensaver immediately.
The companion package must be installed first; the shell plugin never builds code
or installs packages in the background.

## Playback and idle behavior

Keyboard input, clicks, scrolling, touch, or mouse movement dismiss fullscreen playback.
Activity on one output dismisses all outputs through a local session-scoped channel.
Shuffle chooses one decoded module for the whole launch, retaining each module's
saved options. With **All monitors** off, playback uses the focused monitor.

The integration copies the currently installed `omarchy.idle` plugin into
`~/.config/omarchy/plugins/io.github.adamsb6.after-dark-idle/`, retaining its idle
and lock timers, inhibitor handling and stay-awake behavior. It changes only the
screensaver launch command. No packaged Omarchy files are edited. The player uses
Omarchy's screensaver app ID so the normal lock command terminates it.

After an Omarchy update, click **Use on idle** again to refresh the clone from the
new installed service. The installer refuses an unfamiliar launcher implementation
and leaves existing files intact. It also refuses to replace another enabled idle
clone. The package never authenticates or replaces the lock screen.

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
recreated exactly. Some upstream controls approximate original sliders, and effects
that alter a desktop currently operate on upstream's simulated Windows desktop.
Interactive modules are displayed as screensavers: normal fullscreen input dismisses
them. These are candidates for later fidelity work.

Audio assets and playback cues are deferred. The settings schema already reserves
output mute/volume, every module has a versioned audio manifest, and both player
and preview use a shared cue API with single-output ownership. Adding original
soundtracks later does not require replacing the player or configuration model.
See [docs/audio.md](docs/audio.md) for the extension contract.

## Remove

Restore the stock idle service before uninstalling the companion package:

```sh
omarchy-after-dark integration disable
omarchy plugin remove io.github.adamsb6.after-dark-idle
# If you installed the optional bar button:
omarchy plugin remove io.github.adamsb6.after-dark
omarchy pkg remove omarchy-after-dark
```

Saved module settings are retained.

## Licensing

Code is MIT; original Berkeley Systems artwork keeps upstream's separate copyright
treatment. See [LICENSE](LICENSE), [NOTICE](NOTICE), the original notices alongside
assets, and [upstream's license explanation](docs/upstream.md#license).
