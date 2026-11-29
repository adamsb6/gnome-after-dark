# Star Trek Edition

Version 0.4 adds all **16 modules** from the user's two 1992 Windows Star Trek
Edition floppies. Search for **Star Trek** in the native panel or tray picker.
They participate in the normal preview, idle, shuffle, lock and privacy controls.
The original Windows programs are never executed. Artwork, bitmap fonts, text,
questions, planet records, palettes and sounds are recovered resources; animation
and scene layout are new JavaScript reconstructions.

| Module | Recovered material and current behavior |
| --- | --- |
| Brain Cells | Original creature animation; cells fly and stick, with population and periodic clearing controls. |
| Communications | Original preset messages and six bitmap font atlases; Subspace, Klingon, Horta and beam effects, plus editable custom text. |
| Final Exam | 224 original questions with four answers each, timed review and answer reveal, plus interactive scoring. |
| Final Frontier | Original Enterprise and title artwork; reconstructed flybys, third-season blue credits and optional planet. |
| Horta | Original Horta, redshirts and eggs; reconstructed tunnels, movement and fertility. |
| Ion Storm | Original color palettes; reconstructed trails, speed, dot size and interactive palette changes. |
| The Mission | Original Kirk, Scotty, vessels and alien/gag images; reconstructed bridge and viewscreen sequence. |
| Ship Panels | All eight display selections and original display fragments; reconstructed gauges, clock and panel layouts. |
| Planetary Atlas | 73 original planet records, 69 supplied descriptions and original texture parameters/palettes. Planet shading and texture generation are reconstructed. |
| Scotty's Files | Original monochrome schematic layers and technical text; reconstructed composite pages with a drawing reveal. |
| Sickbay | Original diagnostic labels and quotes; reconstructed vital traces and gentle display movement. |
| Sounder | Original JIM.WAV, the shared Star Trek sound library, or WAV files from a user-selected local folder; order, shuffle, random and delay controls. |
| Space | Original ships, stars and nebulae; reconstructed motion, ship/nebula counts and redraw interval. |
| Spock | Original head/body/prop artwork, lyrette and Horta; reconstructed beaming, readings, music, mind-meld and phaser-hole sequence. |
| Tholian Web | Original Enterprise/Tholian ship artwork; reconstructed growing web. |
| Tribbles | Original Tribbles and Klingon; reconstructed falling, reproduction and startled bouncing. |

These are playable translations, not binary emulation or verified frame-for-frame
replicas. Scene composition, procedural planet textures, action selection and
audio cue timing differ from the Windows originals. Ship Panels uses reconstructed
instrument faces. Scotty's Files reuses the original schematic fragments but does
not reproduce the original drawing instruction stream. The Mission implements a
shorter sequence than the original's full collection of gags. Those limits are
kept explicit rather than presenting extracted assets as proof of exact behavior.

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
MIDI conversion additionally uses TiMidity++ and FluidR3 GM. These are development
dependencies; the installed screensaver needs none of them.

```sh
cc tools/kwaj-expand.c -lmspack -o /tmp/kwaj-expand
python tools/admedia.py /path/to/disk1.img /path/to/disk2.img \
  --kwaj /tmp/kwaj-expand -o /tmp/star-trek-expanded
python tools/adstartrek.py /tmp/star-trek-expanded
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

Checks include all 16 render paths through two-minute cycles, PNG dimensions,
original control defaults, animation math, valid requested audio cue IDs, all 224
quiz records, timed review/reveal, planet records, font bounds, Sounder sequencing,
local audio containment and real Qt WebEngine audio
decoding. The GUI test drives the production player with a remapped key, answers
a Final Exam question and verifies the original answer cue decodes at zero volume.
