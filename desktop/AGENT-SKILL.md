---
name: omarchy-after-dark
description: Configure and inspect the local After Dark screensaver collection and Omarchy idle integration.
---

Use `omarchy-after-dark list --json` for module IDs, option names, allowed values and defaults.
Read `omarchy-after-dark settings --json` before editing. Preserve other modules, playback and audio fields.
Pass the complete updated JSON on stdin to `omarchy-after-dark set --json`; writes are validated and atomic.
Run `omarchy-after-dark check --json` afterward. Use `--config PATH` for an isolated settings file.
`omarchy-after-dark open` opens native settings. `omarchy-after-dark launch --force` previews the saved settings on the configured outputs.
Only enable or disable idle integration when requested, using `omarchy-after-dark integration enable|disable`.
Never change packaged Omarchy files. Audio defaults to muted. Preserve the audio settings and versioned cue manifest. Use the control panel to enable output and set volume; per-module audio coverage is in docs/audio.md.
The lock overlay is separate from idle integration: `integration lock-enable|lock-disable`. Change it only while the session is unlocked. Never bypass or delay the native session lock.

Star Trek Edition module IDs begin with `star-trek-`; fidelity notes are in docs/star-trek.md.
The global playback.interactionKey defaults to CapsLock. Use one unmodified key such as F10;
Esc and modifier keys are reserved. Interaction is available only in unlocked playback.
Sounder's optional sound-directory grants access to WAV files in that directory only.
The idle clone recreates its Wayland monitor after timeout changes; refresh an existing
clone with integration enable and reload the shell while unlocked after an upgrade.

The idle clone invokes `launch --idle`: when the lock overlay is enabled it must
request and confirm a native secure session lock before showing any saver. Manual
and preview launch commands remain unlocked. Never replace this with plain launch
in the idle clone, and never fall back to an unlocked saver after a lock failure.
