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
Never change packaged Omarchy files. Audio assets are deferred; preserve the audio settings and versioned cue manifest.
