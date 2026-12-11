# GNOME adaptation

Retain the upstream Git history, licenses, reconstructed animations, catalog and audio bridge. Replace the Omarchy runtime with Python/PyGObject, GTK 4, libadwaita and WebKitGTK 6.0. This avoids depending on Hyprland, Quickshell, Qt WebEngine or version-specific GNOME Shell JavaScript internals.

1. Validate catalog-driven settings, persist atomically and serve only bundled content through an offline URI scheme.
2. Build searchable native preferences, live preview, per-module controls, audio settings and fullscreen playback on GDK monitors.
3. Use Mutter IdleMonitor and GNOME SessionManager over D-Bus. Respect idle inhibitors, dismiss on global activity, close on lock/suspend and monitor changes. Never inhibit or change GNOME locking, blanking or power settings.
4. Ship a per-user installer/uninstaller, desktop launcher and opt-in login service. Provide CLI settings, launch, stop, list and diagnostics.
5. Test validation, path containment, all upstream animation tests, real WebKit rendering, UI interaction, fullscreen and the live GNOME idle service. Record tested versions and limits.

The unlocked saver is not a security boundary. GNOME's own lock screen takes over at its configured deadline. A lock-screen renderer, real desktop capture and Omarchy shell widgets are outside this port's initial scope. Desktop-effect savers use the upstream demo desktop. Ordinary windows cannot draw over GNOME's secure lock screen.

## Lock integration update

Automatic playback now follows GNOME’s native idle-delay plus lock-delay and requests native locking; it never starts an unlocked player. The lock extension waits for locked=true, renders each monitor at native pixel dimensions, and hides the native clock/notification container until input. The first key restores the native controls and propagates to GNOME. Manual previews remain unlocked. This supersedes the original unlocked-only scope above.
