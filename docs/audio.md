# Audio restoration

Audio is opt-in: enable **Play original audio**, adjust volume, then Apply.
The settings thumbnail stays silent. Fullscreen preview, idle playback and the
locked overlay use the saved/draft output preferences, with one audio owner across
all monitors. Per-module Music, Song type, Sounds and Sound effects controls apply
alongside the output controls. The panel reports the selected module's current
audio coverage; unconnected modules stay silent.

Playback covers **36 entries**: eight with music and twenty-eight with effects,
including eleven Star Trek modules. Effects follow animation events (slides, impacts, typing, chalk,
mowing and shots), rather than a timer that plays arbitrary recordings. Some
modules have only part of their effects connected. Music includes the original
Flying Toasters themes, adult/baby 4.0 toaster songs, Hula Twins, Points of View,
Slow Burn, Swirling Magic, Rat Race and You Bet Your Head. Music duration controls
are honored; Toasters Pro also supports one/two/three repetitions and the
anthem/Wagner choice. Rat Race and You Bet Your Head restore their Never/Once/
Twice/Always preferences (counted per musical cue). The duration picker for Points
of View, Slow Burn and Swirling Magic is a desktop addition; their Windows
modules instead offered a MIDI file chooser. Audio timing follows the reconstructed browser animations;
this does not claim an exact emulation of the Windows sound scheduler or MIDI
synthesizer. Toaster karaoke still uses upstream's visual timing.

## What the supplied Deluxe disc contains

`tools/adaudio.py` recovered **573 unique WAV resources and 13 MIDI files** from
After Dark 4.0 Deluxe's `ADE/FILES` tree: **586 playable Ogg Vorbis assets** for
**49 catalog entries**. The Classic pack is included on this disc. Both Marbles
entries share one set of four sounds. The import includes effects whose scene
cue timing is still being restored; importing an asset does not make its playback
complete. See the [per-module inventory](audio-inventory.json) and
[playback coverage](audio-coverage.md) for that distinction.

The importer reads NE/PE resources without running the Windows programs, trims
NE resource padding using the RIFF length, and converts PCM/IMA ADPCM WAVs with
ffmpeg. It preserves resource IDs, typed resource names, source hashes and decoded
durations in `desktop/audio-manifests.json`. Names use both resource type and ID:
a bitmap and a sound can have the same number. No source installer or disc image
is copied into this repository.

MIDI needs a synthesizer, so the imported tracks are rendered at 44.1 kHz with
TiMidity++ 2.15.0 and FluidR3 GM, then encoded to Vorbis quality 4. The notes and
arrangements come from the disc; the instruments can differ from the original
PC's MIDI device. Runtime playback needs no MIDI synthesizer, soundfont, ffmpeg
or Windows compatibility layer. The FluidR3 instrument notice is bundled at
`all/audio/LICENSE.FluidR3`; original After Dark audio keeps the same separate
copyright treatment as the artwork (see NOTICE).

To reproduce the import, extract the archive and ISO into a scratch directory
using bsdtar, preserving the `ADE/FILES` tree, then run:

```sh
python tools/adaudio.py /scratch/ADE/FILES \
  --timidity /path/to/timidity --soundfont /path/to/FluidR3_GM.sf2
node desktop/catalog.mjs
```

The importer overwrites only the generated audio files, manifest and inventory in
this repository. Its input is read-only. `desktop/audio-playback.json` records the
modules with event hooks; it is maintained separately from the extraction result.

## Assets needed from other releases

The most useful next source is a **complete Windows After Dark 10th Anniversary
collection**, with its companion files, rather than isolated `.AD` modules.
Upstream explicitly identifies these absent sources:

- **Toaster 2K:** `Toast2k.ad` / `Toaster 2k.ad`, with their corresponding `Flying
  Toasters.mid` / `Toasters2k.mid`. The two builds reference different filenames;
  a 4.0 toaster song is not silently substituted.
- **Hall of Fame:** `Hall of Fame.ad` **and `hof.srf`**. The music loops live with
  the animated cards in the SRF, not just in the AD module.
- **Aquatic Realm:** `Aqua.ad`, including its Sound resources and any companions.

The supplied **Totally Twisted** disc has now been ingested: 59 embedded WAVs
across its ten matching modules, 12 shared TT_SND.DLL sounds and four MIDI
arrangements. Four inline Flying Toilets sounds duplicate the Deluxe resources
and reuse their existing files. Cue mapping for the Twisted animations remains
pending; the recovered assets do not yet make those modules audible. DAWN.MID
belongs to Mowin' Boris, HORROR.MID to FrankenScreen, MIMEHUNT.MID to Mime Hunt,
and FTTHEME.MID to the unported Coming Soon module. It is not substituted for
Flying Toilets music. The disc also includes modules absent from the browser
catalog; this release does not claim to port those modules.

Star Trek adds 72 distinct original clips and eleven audible modules. The source,
per-module fidelity limits and reproduction commands are in [star-trek.md](star-trek.md).
Across all supplied releases the active cue manifests reference 729 distinct
assets. The remaining source gaps below are not filled by the Twisted disc.

`SWANS.AD` (Swan Lake) and `Toast2.ad` (the 1990 toasters) are absent too. Their
source audio has not been audited, so they are **unverified**, not assertions that
another audio track is required. A matching earlier Windows collection, or the
10th Anniversary archive used by upstream, would allow that check. Similarly,
"no WAV/MIDI found on this disc" does not prove an original module was silent:
it could use a shared library, a generated tone, or a file not yet identified.
This inventory covers the 99 reconstructed entries in this project, not every
licensed expansion ever sold under the After Dark name.

Release/module evidence is in the upstream source descriptions:
[toaster-2k.js](https://github.com/Vortitron/after-dark/blob/gh-pages/all/modules/toaster-2k.js),
[hall-of-fame.js](https://github.com/Vortitron/after-dark/blob/gh-pages/all/modules/hall-of-fame.js),
[aqua.js](https://github.com/Vortitron/after-dark/blob/gh-pages/all/modules/aqua.js),
and [the extraction notes](https://github.com/Vortitron/after-dark/blob/gh-pages/tools/README.md).
The supplied disc's missing-file comparison and WAV/MIDI counts are local findings.

## Playback API

The native host injects `desktop/audio.js` before module code, configures
`{enabled, muted, volume}` and registers the selected versioned cue manifest.
`enabled` expresses monitor ownership; a non-owning output never creates an audio
context. The default persisted preferences remain `{muted: true, volume: 0.7}`.

```js
window.AfterDarkAudio?.effect('1'); // Short effect, overlapping copies allowed.
window.AfterDarkAudio?.music('tellloop'); // Replace the current soundtrack.
window.AfterDarkAudio?.stop('tellloop');
```

Cues are stable original resource IDs or lowercase MIDI stems. Sources are local
URLs relative to the module page (`all/`), validated against the bundle's host,
protocol and origin. The native player also blocks external network requests.
Web Audio reuses decoded buffers within a 64 MiB cache budget, mixes up to 24 voices
and throttles repeated collisions. `play()` resolves to whether it started;
missing/muted/unowned cues return false. Decode failures are reported in the
console and diagnostic `status()`. Stop, mute, page hide and navigation cancel
pending decodes as well as active voices, so audio cannot restart after dismissal.
The small preview does not decode sounds. Music duration uses elapsed time even
when frame rendering slows down. New releases can add cues and hooks without
changing the native player, lock-surface architecture or settings schema.
