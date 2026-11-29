# Star Trek Edition

Version 0.4 adds all **16 modules** from the user's two 1992 Windows Star Trek
Edition floppies. Search for **Star Trek** in the native panel or tray picker.
They participate in the normal preview, idle, shuffle, lock and privacy controls.
Playback does not load Windows programs. Artwork, bitmap fonts, text, questions,
planet records, palettes and sounds are recovered resources. Version 0.4.1 checks
the staging against [recordings of all sixteen originals](star-trek-references.md)
and recovers additional drawing behavior from the original code. Browser animation
and scene layout remain JavaScript translations.

| Module | Recovered material and current behavior |
| --- | --- |
| Brain Cells | Progressive edge arrivals and continuous motion using original creatures; population and clearing controls. |
| Communications | Original messages and six bitmap fonts; distinct transmission mastheads, footer, Horta/redshirt drawing and beam effects. |
| Final Exam | Original 224 questions and interactive scoring inside the recorded gray console, replacing the invented starfield/title. |
| Final Frontier | Original Enterprise, bottom title and planet artwork; slow straight flybys. |
| Horta | Original actors and textures on persistent horizontal green tubes/platforms, replacing the invented brown cavern. |
| Ion Storm | Original signed fixed-point complex-orbit math, scan order, bounded point history and color-speed steps; palette generation remains approximate. |
| The Mission | Separate Kirk, main viewscreen and Jefferies-tube camera scenes using original components. |
| Ship Panels | Standalone instruments on black, matching the recording's clock, coolant gauges, intercom, scanner and other displays. |
| Planetary Atlas | All 73 records, 69 original descriptions, original procedural texture maps and three original photographic maps; alternating title bands and typed text. |
| Scotty's Files | White original schematics with amber headings, magenta annotations and separate views; original technical bitmap fonts. |
| Sickbay | Six original vertical scales, pulse/respiration lamps and 22 recovered diagnostic records, replacing the invented ECG panel. |
| Sounder | Original JIM.WAV, the shared Star Trek sound library, or WAV files from a user-selected local folder; order, shuffle, random and delay controls. |
| Space | Stationary original star sprites and composed colored nebulae; original ships cross the sky. |
| Spock | Composed head, torso, arms and legs, walking and original props; lyrette, scanning, Horta and phaser encounters. |
| Tholian Web | Two Tholian ships weave full-width pink parallel threads, followed by diagonal passes around the original perspective Enterprise. |
| Tribbles | Original full-size tribbles fall into collision piles; the original Klingon window startles them. |

These translations are reference-checked, not verified frame-for-frame replicas.
Fine composition, physics, camera/gag selection and audio cue timing still contain
reconstructions. Ship Panels' Shuttle layout remains unverified. Scotty's Files
does not reproduce the original drawing instruction stream. The supplied binaries
contain no bitmaps for its 2910 hand-phaser group, so that page uses a documented
vector trace of the original recording. The Mission and Spock do not yet reproduce
every original sequence. Atlas uses the original projection tables, with a remaining
source border/last-row ambiguity. See the
[per-module evidence and remaining gaps](star-trek-references.md).

## Interaction and audio

The global **Interactive key** defaults to Caps Lock and can be recorded as F10 or
another single key, including on machines that remap Caps Lock to Control. In
unlocked fullscreen playback, press it to enter or leave interactive mode; Esc
always exits. Final Exam translates it to the original Num Lock behavior, with
1–4 for answers. Planetary Atlas advances a planet and Ion Storm changes colors.
Activity on any output still dismisses the whole session when interaction is off.
Locked playback stays in review mode and activity reveals Omarchy authentication.

**72 unique clips** are available: 71 WAV resources from ST_SND.DLL and JIM.WAV.
Eleven modules use these sounds; Ion Storm, Planetary Atlas, Scotty's Files,
Space and Tholian Web have no embedded clips assigned in this release. This does
not assert that every original generated sound has been reproduced. Audio obeys
the normal mute, volume, per-module sound and single-output ownership settings.
The thumbnail preview is silent. Sounder waits for a clip to finish before its
configured delay, and accepts WAV files in an explicitly selected folder only.
Unreadable, unsupported or empty folders produce a visible message.

Desktop effects use a real capture only with the existing privacy toggle enabled;
otherwise they use the demonstration desktop. The original assets retain their
Paramount/Berkeley Systems notices separately from the code license; see NOTICE.

## Reproduce the import

Extraction needs Python/Pillow, bsdtar, ffmpeg and libmspack development files.
Original Atlas texture recovery additionally needs Unicorn 2.1.4 at import time.
MIDI conversion additionally uses TiMidity++ and FluidR3 GM. These are development
dependencies; the installed screensaver needs none of them.

```sh
cc tools/kwaj-expand.c -lmspack -o /tmp/kwaj-expand
python tools/admedia.py /path/to/disk1.img /path/to/disk2.img \
  --kwaj /tmp/kwaj-expand -o /tmp/star-trek-expanded
python tools/adstartrek.py /tmp/star-trek-expanded
python tools/adstartrek_texture.py /tmp/star-trek-expanded
python tools/admedia.py --twisted /path/to/TTW320CD.ISO -o /tmp/twisted-expanded
python tools/adadditionalaudio.py --startrek /tmp/star-trek-expanded \
  --twisted /tmp/twisted-expanded --soundfont /path/to/FluidR3_GM.sf2
node desktop/catalog.mjs
```

The floppy reader handles FAT12, SZDD and KWAJ/LZH. The Twisted reader obtains the
archive key from the bundled installer's data without running the installer,
selects the General MIDI arrangement, and refuses unsafe paths/conflicts.
Original images/installers are read-only and are not committed. Resource hashes,
descriptions and extracted controls are recorded in star-trek-inventory.json;
additional-audio-inventory.json records the Twisted/Star Trek audio sources.

`adstartrek_texture.py` hash-checks the supplied 1992 binaries before running the
original spectrum, integer FFT, normalization, perturbation and final color-map
combination routines in private 16-bit emulated memory. It also recovers the original
integer sine table, PRNG and globe projection tables.
Unresolved calls and interrupts fail, and every stage has instruction/time limits.
No Windows API or host function is exposed. The generated JSON maps are packaged;
the installed application requires neither Unicorn nor the original binaries.
The font exporter removes the two registration rows beneath the original glyphs,
retaining their exact offsets and ascent/descent metrics.

Checks include all 16 render paths through two-minute cycles, PNG dimensions,
original control defaults, animation math, valid requested audio cue IDs, all 224
quiz records, timed review/reveal, planet records, font bounds, Sounder sequencing,
local audio containment and real Qt WebEngine audio
decoding. The GUI test drives the production player with a remapped key, answers
a Final Exam question and verifies the original answer cue decodes at zero volume.
