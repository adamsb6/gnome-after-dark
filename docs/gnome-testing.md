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
- Live GNOME integration test: a real SessionManager inhibitor prevented playback; the original unlocked implementation also tested the real user-active watch. The updated idle test captures native lock requests and verifies that automatic activation never creates unlocked player windows. Caffeine was temporarily toggled off for this test and restored afterward.
- WebKit audio autoplay was verified with a real decoded soundtrack and active audio voice at zero test volume; the HTTP(S) content filter rejected an external fetch.
- The installer was exercised with a prefix containing spaces; its desktop entry validates with `desktop-file-validate`.

Lock-signal handling was tested without locking the user's live session. These checks do not claim end-to-end authentication testing or physical multi-monitor hardware testing.

## Compatibility boundary

GNOME 45+ is the target, with GTK 4.12+, libadwaita 1.4+ and WebKitGTK 6.0. Manual playback uses public GTK/WebKit APIs; locked playback uses the bundled Shell extension with explicit version targets.

The current [Mutter 51.2 IdleMonitor interface](https://github.com/GNOME/mutter/blob/51.2/data/dbus-interfaces/org.gnome.Mutter.IdleMonitor.xml) retains `GetIdletime`, `AddUserActiveWatch`, `RemoveWatch` and `WatchFired` with the signatures used here. This is an API compatibility check, not a runtime test of GNOME 51. Runtime evidence above is specifically from 50.4.

CI separately checks Ubuntu 24.04's GTK/WebKit stack with Xvfb and explicit test D-Bus services. Run `tests/gnome/idle_smoke.py` on GNOME for actual desktop integration testing; it intentionally refuses to assert activation when another application is inhibiting idle.

## Show on lock

Tested locally in a private GNOME Shell 50.4 instance, with two virtual monitors
(1280×720 and 1024×768), separate settings/data directories and its own session
bus. The selected animation renders at each monitor’s native resolution, with the clock
and notifications hidden until input. A virtual keyboard key restores the native
password prompt and stops playback without unlocking. Screenshots were inspected. The real session's logind
LockedHint was not modified by this isolated test.

- The default-on migration preserves saved preferences and explicit false values.
- The private Mutter/WebKit renderer produces changing 3440×1440 PNG frames and stops on
  SIGTERM. It never presents a window on the live user's display.
- Actual Shell tests cover two-monitor locked playback, an accessible password
  prompt while remaining locked, switching the option off, primary-monitor-only
  mode, renderer failure fallback and actor/process/file cleanup after the native
  unlock transition. The test simulates completed authentication only in its
  disposable Shell; it does not enter or validate a real password.
- Unit tests additionally cover late callbacks and a single display wake, avoiding
  repeated wake-ups that would defeat GNOME's power policy.
- Staged installation/uninstallation includes the extension and absolute config/
  renderer paths, and retains saved preferences.

Run `python3 tests/gnome/lock_renderer_smoke.py` for the private renderer and
`python3 tests/gnome/lock_shell_smoke.py` for the isolated Shell tests. The latter
requires a password-enabled local account and the full Shell runtime; its temporary
Eval-enabled driver is never installed in the user's actual session.

The extension uses `St.ImageContent` with the appropriate Cogl context on recent
Shell versions. The live tests caught both the removed `Clutter.Image` API and a
St.Widget background obscuring its image content. Metadata lists versions 45–51
as compatibility targets; runtime testing is on 50.4. Suspend/resume, real password
verification and physical monitor hotplug have not been tested for the extension.
