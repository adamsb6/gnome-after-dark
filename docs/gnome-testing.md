# GNOME port validation

Local environment: Fedora 44 Workstation, GNOME Shell 50.4 / Mutter 50, Wayland, GTK 4.22.4, libadwaita 1.9.3, WebKitGTK 2.52.5, one 3440-pixel-wide display. GUI runs used Mesa software rendering inside the development sandbox; normal installations retain WebKit/GTK's default renderer.

## Completed checks

- All 127 catalog defaults and every enumerated choice validate; all 349 controls remain available.
- Model tests cover atomic persistence, explicit false settings, conflicting writes, corrupt/oversized settings policy, invalid types/ranges and local-content traversal/symlink containment.
- Lifecycle tests cover inhibitor gating, idle thresholds, unavailable services, lock-before-launch, cancellation of an in-flight launch and cleanup of late activity watches.
- All inherited animation, audio, desktop-rendering, resolution, interaction and Star Trek regression suites pass.
- Real WebKit loaded all 127 modules without uncaught JavaScript or resource errors. The 115 decoded modules all created canvas elements; the 12 CSS variants use DOM/CSS animation. Representative frame snapshots were inspected.
- Native GUI smoke test: search finds 16 Star Trek modules; per-module controls, Apply and Revert work; fullscreen covers the live monitor; motion and the lock notification handler dismiss playback.
- A separate headless Mutter compositor with 1280×720 and 1024×768 virtual monitors passed the same fullscreen/dismissal test with two player windows. The lock/session-manager services in this isolated compositor used test fixtures.
- Live GNOME integration test: a real SessionManager inhibitor prevented playback; after its release the real Mutter idle counter launched fullscreen playback; actual virtual-pointer input fired the real user-active watch and dismissed playback. Caffeine was temporarily toggled off for this test and restored afterward.
- WebKit audio autoplay was verified with a real decoded soundtrack and active audio voice at zero test volume; the HTTP(S) content filter rejected an external fetch.
- The installer was exercised with a prefix containing spaces; its desktop entry validates with `desktop-file-validate`.

Lock-signal handling was tested without locking the user's live session. These checks do not claim end-to-end authentication testing or physical multi-monitor hardware testing.

## Compatibility boundary

GNOME 45+ is the target, with GTK 4.12+, libadwaita 1.4+ and WebKitGTK 6.0. The port does not load code into GNOME Shell and has no Shell-version whitelist.

The current [Mutter 51.2 IdleMonitor interface](https://github.com/GNOME/mutter/blob/51.2/data/dbus-interfaces/org.gnome.Mutter.IdleMonitor.xml) retains `GetIdletime`, `AddUserActiveWatch`, `RemoveWatch` and `WatchFired` with the signatures used here. This is an API compatibility check, not a runtime test of GNOME 51. Runtime evidence above is specifically from 50.4.

CI separately checks Ubuntu 24.04's GTK/WebKit stack with Xvfb and explicit test D-Bus services. Run `tests/gnome/idle_smoke.py` on GNOME for actual desktop integration testing; it intentionally refuses to assert activation when another application is inhibiting idle.

## Show on lock: pending live validation

The new default-on option and migration preserve saved selections/options and
explicit false values. Unit tests cover the Shell extension's lock-only startup,
non-interactive frame actors, native lock-state preservation, single display wake,
multiple monitors, disabling the option, late callbacks and renderer failures.
A staged installation includes the extension and absolute renderer/config paths.

Live renderer and lock integration are **not yet verified**. The current task
sandbox refuses the private D-Bus socket (`Operation not permitted`), prevents
updating the user's installed application/extension and restricts network access.
The prior runtime evidence above applies to the idle player, not this extension.

Next validation steps with desktop access:

1. Run `python3 tests/gnome/lock_renderer_smoke.py` (isolated compositor, no live lock).
2. Install with `./bin/install`; ensure the extension is loaded (first installation
   may need logout/login).
3. Verify manual and automatic locks show the selected animation; test unlock,
   wrong-password rejection, switching users, suspend/resume, display blanking,
   monitor changes and turning **Show on lock** off. Confirm disable/crash fallback.
4. Repeat on supported Shell versions before treating the metadata compatibility
   list as runtime-tested.
